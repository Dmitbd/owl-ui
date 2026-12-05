"""Current-target cast clocks, GUID changes, aura-independent placement and shared Owl layout."""
from unit_frames_config_test import new_session, finish_loading


def session(initial=""):
    lua = new_session()
    lua.execute(r'''
advance_time(100)
units.player.guid="PLAYER"
units.target={hp=100,max=100,reaction=2,name="Цель",level=83,guid="TARGET-A",
    powerType=0,powerToken="MANA",power=100,maxPower=100}
function close(a,b) return math.abs(a-b)<.000001 end
function cast(name,duration,id,channel,unit)
    unit=unit or "target"
    local c={name=name,start=GetTime(),finish=GetTime()+duration,id=id,icon="spell-icon"}
    if channel then activeChannels.target=c;activeCasts.target=nil
    else activeCasts.target=c;activeChannels.target=nil end
    dispatch(channel and "UNIT_SPELLCAST_CHANNEL_START" or "UNIT_SPELLCAST_START",unit,name,"",id)
    return c
end
function stop(c,channel,event)
    if channel then activeChannels.target=nil else activeCasts.target=nil end
    dispatch(event or (channel and "UNIT_SPELLCAST_CHANNEL_STOP" or "UNIT_SPELLCAST_STOP"),"target",c.name,"",c.id)
end
function timers(text,fraction)
    assert(bar:IsVisible() and bar.timeText.text==text,"target cast timer: "..tostring(bar.timeText.text))
    assert(close(bar.fill.value,fraction),"target cast progress")
end
''')
    lua.execute(initial)
    finish_loading(lua)
    lua.execute(r'''
bar=assert(panel("target").castBar,"target must have a castbar above its debuffs")
''')
    return lua


lua = session(r'''
activeCasts.target={name="Уже начатый каст",start=GetTime()-1,finish=GetTime()+3,id=1,icon="restored-icon"}
''')
lua.execute(r'''
assert(bar:GetHeight()==24 and bar:GetWidth()+4+bar.iconFrame:GetWidth()==panel("target"):GetWidth())
assert(bar.iconFrame:GetWidth()==30 and bar.iconFrame:GetHeight()==30)
local p,r,a,x,y=bar:GetPoint()
assert(p=="BOTTOMRIGHT" and r==panel("target").debuffs and a=="TOPRIGHT" and x==0)
assert(y-(bar.iconFrame:GetHeight()-bar:GetHeight())/2==16,"the whole icon/bar must clear the aura row")
assert(bar:GetParent()==panel("target") and not panel("target").debuffs:IsShown())
timers("3.0 / 4.0",.25)
assert(bar.icon.texture=="restored-icon" and bar.iconFrame:IsVisible(),"hidden empty auras cannot hide the castbar")
for _,patch in ipairs(bar.lag) do assert(not patch:IsShown(),"target must not inherit player latency") end
advance_time(1);timers("2.0 / 4.0",.5)
activeCasts.target=nil;dispatch("UNIT_SPELLCAST_STOP","target","Уже начатый каст","",1)
assert(bar.state=="finished" and bar.fill.color[2]==173/255)
advance_time(1.1);assert(not bar:IsShown())
local c=cast("Задержанный каст",3,2)
advance_time(1)
c.start,c.finish=c.start+.5,c.finish+.5
dispatch("UNIT_SPELLCAST_DELAYED","target",c.name,"",2)
assert(bar.timeText.text:find("+0.5",1,true) and bar.timeText.text:find("2.5 / 3.0",1,true))
assert(close(bar.fill.value,1/6))
-- Independent player and target clocks, including their separate latency data.
dispatch("UNIT_SPELLCAST_SENT","player","Каст игрока","","Цель")
advance_time(.2)
activeCasts.player={name="Каст игрока",start=GetTime(),finish=GetTime()+4,id=90,icon="player-icon"}
dispatch("UNIT_SPELLCAST_START","player","Каст игрока","",90)
assert(bar.state=="cast" and panel("player").castBar.state=="cast" and not bar.latencyFraction)
stop(c,false,"UNIT_SPELLCAST_INTERRUPTED")
assert(bar.finishReason=="interrupted" and panel("player").castBar.state=="cast")
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_INTERRUPT","ENEMY","Прерыватель",0,
    "TARGET-A","Цель",0,1766,"Пинок",1,123,c.name,1)
assert(bar.nameText.text:find("Прерыватель",1,true))
''')

lua = session()
lua.execute(r'''
local c=cast("Гроза",10,11,true)
timers("10.0 / 10.0",1)
assert(bar.tickCount==10)
advance_time(2);timers("8.0 / 10.0",.8)
c.start,c.finish=c.start-.5,c.finish-1
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE","target",c.name,"",11)
assert(bar.timeText.text:find("-0.5",1,true))
activeChannels.target=nil
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE","target",c.name,"",11)
assert(bar.state=="channel","a transient missing snapshot cannot erase a confirmed channel")
activeChannels.target=c
stop(c,true)
assert(bar.fill.value==0)
cast("Неизвестный поток",6,12,true)
assert(bar.tickCount==0)
for _,tick in ipairs(bar.ticks) do assert(not tick:IsShown()) end
run_slash("config on")
assert(bar:IsVisible() and bar.timeText.text~="")
local frozen=bar.timeText.text
advance_time(20);assert(bar.timeText.text==frozen)
activeChannels.target={name="Гроза",start=GetTime()-2,finish=GetTime()+8,icon="channel-icon"}
run_slash("config off");timers("8.0 / 10.0",.8)
dispatch("PLAYER_LEAVING_WORLD");assert(not bar:IsShown())
dispatch("PLAYER_ENTERING_WORLD");timers("8.0 / 10.0",.8)
''')

lua = session()
lua.execute(r'''
local old=cast("Одинаковый каст",4,21)
units.target.guid="TARGET-B"
activeCasts.target={name=old.name,start=GetTime(),finish=GetTime()+6,id=22,icon="new-icon"}
dispatch("PLAYER_TARGET_CHANGED");timers("6.0 / 6.0",0)
for _,event in ipairs({"UNIT_SPELLCAST_STOP","UNIT_SPELLCAST_FAILED","UNIT_SPELLCAST_INTERRUPTED"}) do
    dispatch(event,"target",old.name,"",21)
end
assert(bar.state=="cast" and bar.castID==22)
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_INTERRUPT","ENEMY","Старая цель",0,
    "TARGET-A","Цель",0,1766,"Пинок",1,123,old.name,1)
assert(bar.state=="cast" and not bar.nameText.text:find("Старая",1,true))
-- A GUID change detected before PLAYER_TARGET_CHANGED also removes the old display.
units.target.guid="TARGET-C";activeCasts.target=nil
advance_time(.01);assert(not bar:IsShown())
cast("Новый каст",4,23)
units.target.dead=true;advance_time(.01);assert(not bar:IsShown())
units.target.dead=nil
cast("Последний каст",4,24)
units.target=nil;activeCasts.target=nil;dispatch("PLAYER_TARGET_CHANGED")
assert(not bar:IsShown())
''')

lua = session()
lua.execute(r'''
-- Alias unit events must work without being mistaken for the player's cast.
units.focus=units.target
local c=cast("Каст через focus",3,31,false,"focus")
timers("3.0 / 3.0",0)
stop(c,false,"UNIT_SPELLCAST_FAILED")
dispatch("UNIT_SPELLCAST_STOP","target",c.name,"",31)
assert(bar.finishReason=="failed" and bar.fill.color[1]==199/255)
-- A late ID-less STOP after selecting an already-channeling target cannot cancel it.
activeChannels.target={name="Гроза",start=GetTime(),finish=GetTime()+10,icon="channel-icon"}
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Гроза","")
advance_time(.01)
assert(bar.state=="channel")
activeChannels.target=nil
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Гроза","")
assert(bar.state=="finished")
''')

lua = session(r'''
quartzModules={}
for _,name in ipairs({"Player","Target","Swing"}) do
    quartzModules[name]={enabled=true,IsEnabled=function(self) return self.enabled end,ApplySettings=function() end}
end
mockQuartz={GetModule=function(self,name) return quartzModules[name] end,
    DisableModule=function(self,name) quartzModules[name].enabled=false end,
    EnableModule=function(self,name) quartzModules[name].enabled=true end,
    ApplySettings=function(self) self:EnableModule("Player"); self:EnableModule("Target") end}
local ace={GetAddon=function(self,name) assert(name=="Quartz3"); return mockQuartz end}
LibStub=function(name) assert(name=="AceAddon-3.0"); return ace end
''')
lua.execute(r'''
assert(not quartzModules.Player.enabled and not quartzModules.Target.enabled and quartzModules.Swing.enabled)
mockQuartz:ApplySettings()
assert(not quartzModules.Player.enabled and not quartzModules.Target.enabled and quartzModules.Swing.enabled)
mockQuartz:EnableModule("Target")
assert(not quartzModules.Target.enabled,"profile/settings refresh must not restore a duplicate target castbar")
''')

review_cases = {
    "late START cannot borrow the previous target's ID": r'''
units.target.guid="TARGET-B"
activeChannels.target={name="Beam",start=GetTime(),finish=GetTime()+10,icon="beam"}
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_SPELLCAST_CHANNEL_START","target","Beam","",71)
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Beam","",71)
advance_time(.01)
assert(bar.state=="channel" and not bar.castID,"late START/STOP must not terminate the restored target channel")
''',
    "duplicate alias START preserves accumulated delay": r'''
local c=cast("Beam",10,72,true)
c.start,c.finish=c.start+.5,c.finish+.5
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE","target",c.name,"",72)
local before=bar.timeText.text
units.focus=units.target
dispatch("UNIT_SPELLCAST_CHANNEL_START","focus",c.name,"",72)
assert(bar.timeText.text==before and bar.delay ~= 0,"duplicate alias START cannot reset delay")
''',
    "API may clear later than the first frame after STOP": r'''
activeChannels.target={name="Beam",start=GetTime(),finish=GetTime()+10,icon="beam"}
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Beam","")
advance_time(.01)
assert(bar.state=="channel")
activeChannels.target=nil
advance_time(.01)
assert(bar.state=="finished","a confirmed canceled channel must not run to its original deadline")
''',
    "ordinary STOP cannot overwrite a pending interruption": r'''
activeChannels.target={name="Beam",start=GetTime(),finish=GetTime()+10,icon="beam"}
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_SPELLCAST_INTERRUPTED","target","Beam","")
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Beam","")
activeChannels.target=nil
advance_time(.01)
assert(bar.finishReason=="interrupted" and bar.fill.color[1]==199/255,"interruption must outrank ordinary STOP")
activeChannels.target={name="Beam",start=GetTime(),finish=GetTime()+10,icon="beam"}
dispatch("PLAYER_TARGET_CHANGED")
dispatch("UNIT_SPELLCAST_INTERRUPTED","target","Beam","")
activeChannels.target=nil
dispatch("UNIT_SPELLCAST_CHANNEL_STOP","target","Beam","")
assert(bar.finishReason=="interrupted","clearing API between the two events cannot lose the earlier interruption")
''',
    "repeated spell retains its confirmed interrupter": r'''
local c=cast("Fireball",3,12)
stop(c,false)
advance_time(.2)
c=cast("Fireball",3,13)
activeCasts.target=nil
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_INTERRUPT","ENEMY","Kicker",0,
    "TARGET-A","Цель",0,1766,"Пинок",1,123,c.name,1)
dispatch("UNIT_SPELLCAST_INTERRUPTED","target",c.name,"",13)
assert(bar.finishReason=="interrupted" and bar.nameText.text:find("Kicker",1,true),"same-name predecessor cannot swallow the current interrupter")
''',
    "fresh interrupt log takes precedence over an older candidate": r'''
local c=cast("Fireball",3,12)
stop(c,false)
advance_time(.2)
c=cast("Fireball",3,13)
advance_time(.2)
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_INTERRUPT","ENEMY","Old",0,
    "TARGET-A","Цель",0,1766,"Пинок",1,123,c.name,1)
advance_time(.9)
activeCasts.target=nil
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_INTERRUPT","ENEMY","Fresh",0,
    "TARGET-A","Цель",0,1766,"Пинок",1,123,c.name,1)
assert(bar.nameText.text:find("Fresh",1,true),"a fresh confirmed source must outrank the previous candidate")
''',
}
failures = []
for name, script in review_cases.items():
    try:
        session().execute(script)
    except Exception as error:
        failures.append(f"{name}: {error}")
if failures:
    raise AssertionError("\n".join(failures))

print("PASS: Lua 5.1; target casts, clocks, GUID/IDs, duplicate START, late STOP/API, interrupt priority/source, preview and Quartz replacement.")
