-- DI Quiet Studio 4 | load this script from its original folder in the extracted kit
local R = reaper
local function warn(s) R.MB(s, "DI Quiet Studio", 0) end
local folder = debug.getinfo(1,"S").source:sub(2):match("^(.*)[/\\]")
local app = folder .. "\\..\\DIQuiet\\DIQuiet.exe"
if not R.file_exists(app) then return warn("Keep the REAPER and DIQuiet folders together. Load the action from the extracted kit.") end
local project = R.EnumProjects(-1,"")
if R.CountSelectedMediaItems(project)~=1 then return warn("Select one mono DI item.") end
local item = R.GetSelectedMediaItem(project,0)
local take = R.GetActiveTake(item)
if not take or R.TakeIsMIDI(take) then return warn("Select an audio take.") end
local src = R.GetMediaItemTake_Source(take)
local file = R.GetMediaSourceFileName(src)
local function val(t,k) return R.GetMediaItemTakeInfo_Value(t,k) end
local function itemval(k) return R.GetMediaItemInfo_Value(item,k) end
local function basic()
 return R.GetMediaSourceType(R.GetMediaItemTake_Source(take))=="WAVE" and
  R.GetTakeNumStretchMarkers(take)==0 and R.TakeFX_GetCount(take)==0 and
  R.CountTakeEnvelopes(take)==0 and val(take,'D_PLAYRATE')==1 and val(take,'D_PITCH')==0 and
  val(take,'I_CHANMODE')==0 and itemval('B_ALLTAKESPLAY')==0
end
if not file:lower():match('%.wav$') or R.GetMediaSourceNumChannels(src)~=1 or not basic() then
 return warn("Use a plain mono WAV take without take FX, envelopes, stretching, pitch changes or Play all takes. Glue an edited copy first if needed.")
end
local job = R.genGuid():gsub("[^%x]","")
local answer = os.getenv('TEMP').."\\DIQuiet-"..job..".txt"
local started = R.time_precise()
local ok = R.ExecProcess('"'..app..'" --job '..job..' "'..file..'"',-1)
if not ok then return warn("Could not launch DI Quiet Studio.") end
local function apply(mode,path)
 if R.EnumProjects(-1,"")~=project or not R.ValidatePtr2(project,item,'MediaItem*') or
    not R.ValidatePtr2(project,take,'MediaItem_Take*') or R.GetActiveTake(item)~=take or
    R.GetMediaItemTake_Source(take)~=src or not basic() then
  return warn("Project or source changed. No edits made. Your WAV is saved at\n"..path)
 end
 if R.GetPlayState() & 4 ~= 0 then return warn("Recording in progress. Import the saved WAV later.\n"..path) end
 if mode~='take' and mode~='track' then return end
 if path:sub(1,#file-4)~=file:sub(1,-5) or not path:sub(#file-3):match("^ %- DI Quiet[%d ]*%.wav$") then
  return warn("Unexpected output path. No edits made.\n"..path)
 end
 local audio=R.PCM_Source_CreateFromFile(path)
 if not audio then return warn("Unable to open the output file.") end
 if math.abs(R.GetMediaSourceLength(audio)-R.GetMediaSourceLength(src))>0.00001 or R.GetMediaSourceSampleRate(audio)~=R.GetMediaSourceSampleRate(src) then
  R.PCM_Source_Destroy(audio)
  return warn("Duration or sample rate changed. No edits made.")
 end
 R.Undo_BeginBlock2(project)
 local target=item
 if mode=='track' then
  local idx=R.CountTracks(project)
  R.InsertTrackAtIndex(idx,true)
  local tr=R.GetTrack(project,idx)
  R.GetSetMediaTrackInfo_String(tr,"P_NAME","DI Quiet - processed",true)
  R.SetMediaTrackInfo_Value(tr,"B_MUTE",1)
  target=R.AddMediaItemToTrack(tr)
  for _,k in ipairs({'D_POSITION','D_LENGTH','D_FADEINLEN','D_FADEOUTLEN','C_FADEINSHAPE','C_FADEOUTSHAPE','B_LOOPSRC','D_VOL'}) do
   R.SetMediaItemInfo_Value(target,k,itemval(k))
  end
 end
 local t=R.AddTakeToMediaItem(target)
 if t and R.SetMediaItemTake_Source(t,audio) then
  for _,k in ipairs({'D_STARTOFFS','D_VOL','D_PAN'}) do R.SetMediaItemTakeInfo_Value(t,k,val(take,k)) end
  R.GetSetMediaItemTakeInfo_String(t,"P_NAME","Studio 4 - "..path:match("[^/\\]+$"),true)
  R.SetActiveTake(t)
  R.UpdateItemInProject(target)
  R.UpdateArrange()
 else
  warn("Could not attach the source. Undo the insertion and use the saved WAV.")
 end
 R.Undo_EndBlock2(project,"DI Quiet - add processed "..mode,-1)
end
local nextPoll=0
local function poll()
 local now=R.time_precise()
 if now-started>3600 then return warn("Studio link timed out. Use the exported WAV instead.") end
 if now<nextPoll then return R.defer(poll) end
 nextPoll=now+0.4
 local f=io.open(answer,"rb")
 if not f then return R.defer(poll) end
 local mode=f:read("*l")
 if mode then mode=mode:gsub("%s+$","") end
 local path=f:read("*a")
 f:close()
 if not mode or (mode~="cancel" and #path==0) then return R.defer(poll) end
 os.remove(answer)
 if mode~="cancel" then apply(mode,path) end
end
R.defer(poll)
