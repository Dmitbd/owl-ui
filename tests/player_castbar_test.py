"""Exercise the player's actual TOC-loaded castbar against original 12340 event payloads."""
from unit_frames_config_test import new_session, finish_loading


def session():
    lua = new_session()
    finish_loading(lua)
    lua.execute(r'''
units.player.guid = "PLAYER"
bar = assert(panel("player").castBar, "the chosen player castbar must exist")
advance_time(100) -- A client uptime fixture allows channel pushback without negative API timestamps.
function close(a,b) return math.abs(a-b) < .000001 end
function cast(name, duration, id, unit, channel)
    unit = unit or "player"
    local info = {name=name, start=GetTime(), finish=GetTime()+duration, id=id,
        icon="Interface\\Icons\\Spell_Nature_Cyclone"}
    if channel then activeChannels[unit] = info; activeCasts[unit] = nil
    else activeCasts[unit] = info; activeChannels[unit] = nil end
    dispatch(channel and "UNIT_SPELLCAST_CHANNEL_START" or "UNIT_SPELLCAST_START", unit, name, "", id)
    return info
end
function timers(want, fraction)
    assert(bar:IsVisible() and bar.timeText.text == want, "cast timer: expected "..want..", got "..bar.timeText.text)
    assert(close(bar.fill.value, fraction), "wrong cast progress")
end
function stop(name, id, channel, unit)
    unit = unit or "player"
    if channel then activeChannels[unit] = nil else activeCasts[unit] = nil end
    dispatch(channel and "UNIT_SPELLCAST_CHANNEL_STOP" or "UNIT_SPELLCAST_STOP", unit, name, "", id)
end
function check_lag_bounds(low, high)
    local count = 0
    for _, patch in ipairs(bar.lag) do
        if patch:IsShown() then
            local _, owner, _, x = patch:GetPoint()
            assert(owner == bar.fill and x >= low-.000001 and x+patch.width <= high+.000001,
                "latency artwork leaked outside its rounded span")
            count = count+1
        end
    end
    assert(count > 0)
end
''')
    return lua


lua = session()
lua.execute(r'''
assert(not bar:IsShown())
assert(bar:GetWidth() + 4 + bar.iconFrame:GetWidth() == panel("player").resource:GetWidth(),
    "the castbar and its icon must fit the resource width together")
assert(bar:GetHeight() == 24 and bar.iconFrame:GetWidth() == 30 and bar.iconFrame:GetHeight() == 30 and not bar.mouse)
local point, relative, anchor, x, y = bar:GetPoint()
assert(point == "RIGHT" and relative == panel("player").swing and anchor == "TOPRIGHT" and x == 0 and y == 30,
    "shrinking the strip must retain the icon center and attached proc/aura baselines")
assert(bar:GetParent() == UIParent, "vehicle casts must not inherit the hidden player unit button")
assert(not CastingBarFrame:IsShown() and next(CastingBarFrame.events) == nil)
dispatch("UNIT_SPELLCAST_SENT", "player", "Звёздный огонь", "", "Цель")
advance_time(.2)
local c = cast("Звёздный огонь", 2, 1)
assert(not panel("player").swing:IsShown() and bar:IsVisible(), "the castbar must work without an active swing")
assert(bar.icon.texture == c.icon and bar.icon:IsShown())
timers("2.0 / 2.0", 0)
assert(close(bar.latencyFraction, .1))
check_lag_bounds(219.6, 244)
advance_time(1); timers("1.0 / 2.0", .5)
dispatch("PLAYER_REGEN_ENABLED")
assert(close(bar.latencyFraction, .1), "an unrelated settings refresh cannot erase a measured active-cast latency")
check_lag_bounds(219.6, 244)
c.start, c.finish = c.start+.5, c.finish+.5
dispatch("UNIT_SPELLCAST_DELAYED", "player", c.name, "", 1)
assert(bar.timeText.text:find("+0.5",1,true) and bar.timeText.text:find("1.5 / 2.0",1,true))
assert(close(bar.fill.value,.25))
stop(c.name, 1)
assert(bar.state == "finished" and bar.fill.value == 1 and bar.timeText.text == "")
assert(bar.fill.color[2] == 173/255, "successful completion uses the shared green")
advance_time(.5); assert(bar:IsVisible() and close(bar:GetAlpha(), .5))
advance_time(.6); assert(not bar:IsShown() and bar.nameText.text == "" and not bar.icon:IsShown())
-- Duplicate/late STOP and a normal instant spell cannot manufacture a new cast.
dispatch("UNIT_SPELLCAST_STOP", "player", c.name, "", 1)
dispatch("UNIT_SPELLCAST_SUCCEEDED", "player", "Лунный огонь", "", 2)
assert(not bar:IsShown())
''')

lua = session()
lua.execute(r'''
dispatch("UNIT_SPELLCAST_SENT", "player", "Гроза", "", "Цель")
advance_time(.2)
local c = cast("Гроза", 10, 11, "player", true)
timers("10.0 / 10.0", 1)
assert(bar.fill.color[1] == 79/255 and bar.fill.color[2] == 115/255)
check_lag_bounds(0, 4.88)
assert(bar.tickCount == 10 and #bar.ticks == 10)
advance_time(2); timers("8.0 / 10.0", .8)
c.start, c.finish = c.start-.5, c.finish-1
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE", "player", c.name, "", 11)
assert(close(bar.startTime,c.start) and close(bar.endTime,c.finish))
assert(bar.timeText.text:find("-0.5",1,true))
c.start, c.finish = c.start+1, c.finish+1
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE", "player", c.name, "", 11)
assert(bar.timeText.text:find("+0.5",1,true), "a channel shift in the opposite direction needs its actual sign")
-- A new shorter channel must remove every old surplus marker even without a prior STOP.
cast("Спокойствие", 8, 12, "player", true)
assert(bar.tickCount == 4)
for i, tick in ipairs(bar.ticks) do assert(tick:IsShown() == (i <= 4)) end
cast("Неизвестный поток", 6, 13, "player", true)
assert(bar.tickCount == 0)
for _, tick in ipairs(bar.ticks) do assert(not tick:IsShown()) end
stop("Неизвестный поток",13,true)
assert(bar.fill.value == 0 and bar.state == "finished")
cast("Гроза", 10, 14, "player", true)
local frames, textures = created_frame_count(), #bar.fill.regions
run_slash("config on")
assert(bar:IsVisible() and bar.tickCount == 10 and bar.timeText.text == "5.0 / 10.0")
advance_time(20)
assert(bar.timeText.text == "5.0 / 10.0", "preview must not turn into a live expired timer")
c = activeChannels.player
c.start, c.finish = GetTime()-2, GetTime()+8
run_slash("config off"); timers("8.0 / 10.0", .8)
assert(created_frame_count() == frames and #bar.fill.regions == textures)
dispatch("PLAYER_LEAVING_WORLD")
assert(not bar:IsShown())
dispatch("PLAYER_ENTERING_WORLD"); timers("8.0 / 10.0", .8)
''')

lua = session()
lua.execute(r'''
local a = cast("Одинаковый каст", 3, 21)
advance_time(.2)
local b = cast("Одинаковый каст", 4, 22)
dispatch("UNIT_SPELLCAST_STOP", "player", a.name, "", 21)
dispatch("UNIT_SPELLCAST_FAILED", "player", a.name, "", 21)
dispatch("UNIT_SPELLCAST_INTERRUPTED", "player", a.name, "", 21)
assert(bar.state == "cast" and bar.castID == 22, "an old cast ID must not stop its replacement")
activeCasts.player = nil
dispatch("UNIT_SPELLCAST_INTERRUPTED", "player", b.name, "", 22)
assert(bar.state == "finished" and bar.fill.color[1] == 199/255)
dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), "SPELL_INTERRUPT", "ENEMY", "Прерыватель", 0,
    "PLAYER", "Игрок", 0, 1766, "Пинок", 1, 123, b.name, 1)
assert(bar.nameText.text:find("Прерыватель",1,true))
local fresh = cast(b.name, 3, 23)
dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), "SPELL_INTERRUPT", "ENEMY", "Старый", 0,
    "PLAYER", "Игрок", 0, 1766, "Пинок", 1, 123, b.name, 1)
assert(bar.state == "cast" and not bar.nameText.text:find("Старый",1,true))
-- Failure without STOP must also terminate the matching cast; a subsequent STOP cannot recolor it green.
activeCasts.player = nil
dispatch("UNIT_SPELLCAST_FAILED", "player", fresh.name, "", 23)
dispatch("UNIT_SPELLCAST_STOP", "player", fresh.name, "", 23)
assert(bar.state == "finished" and bar.finishReason == "failed" and bar.fill.color[1] == 199/255)
advance_time(1.1)
-- Vehicle events use the 12340 token and remain visible while the custom player button is hidden.
setVehicleUI(true)
units.vehicle.guid = "VEHICLE"
cast("Транспортное заклинание", 2, 31, "vehicle")
timers("2.0 / 2.0",0)
assert(not panel("player"):IsVisible())
activeCasts.vehicle = nil
setVehicleUI(false)
dispatch("UNIT_EXITED_VEHICLE", "player")
assert(not bar:IsShown())
''')

lua = session()
lua.execute(r'''
-- Repeated identical latency geometry must reappear after explicit hiding and fade cleanup.
for id = 1, 2 do
    dispatch("UNIT_SPELLCAST_SENT", "player", "Повторный каст", "", "Цель")
    advance_time(.25)
    cast("Повторный каст", 2, id)
    check_lag_bounds(213.5, 244)
    stop("Повторный каст", id)
    advance_time(1.1)
end
-- Latency from another spell must not be borrowed, nor guessed after a fresh restore.
dispatch("UNIT_SPELLCAST_SENT", "player", "Другой каст", "", "Цель")
cast("Новый каст", 2, 3)
assert(not bar.latencyFraction)
for _, patch in ipairs(bar.lag) do assert(not patch:IsShown()) end
''')

lua = new_session()
lua.execute(r'''
quartzDisabled = {}
quartzPlayer = {enabled=true, IsEnabled=function(self) return self.enabled end}
mockQuartz = {GetModule=function(self, name) if name == "Target" then return end; assert(name == "Player"); return quartzPlayer end,
    EnableModule=function(self,name) assert(name == "Player"); quartzPlayer.enabled=true end,
    DisableModule=function(self,name) quartzDisabled[#quartzDisabled+1]=name; quartzPlayer.enabled=false end}
function mockQuartz:ApplySettings()
    self:EnableModule("Player")
    quartzPlayer:ApplySettings()
end
function quartzPlayer:ApplySettings()
    CastingBarFrame:RegisterEvent("UNIT_SPELLCAST_START")
    CastingBarFrame:Show()
end
local ace = {GetAddon=function(self,name,silent) assert(name == "Quartz3" and silent); return mockQuartz end}
LibStub = function(name, silent) assert(name == "AceAddon-3.0" and silent); return ace end
activeCasts.player = {name="Каст после входа", start=0, finish=3, id=41, icon="icon"}
''')
finish_loading(lua)
lua.execute(r'''
assert(#quartzDisabled == 1 and quartzDisabled[1] == "Player", "only the old player cast module may be disabled")
assert(panel("player").castBar:IsVisible() and panel("player").castBar.timeText.text == "3.0 / 3.0")
for _ = 1, 2 do
    mockQuartz:ApplySettings()
    assert(not quartzPlayer.enabled and not CastingBarFrame:IsShown() and next(CastingBarFrame.events) == nil,
        "Quartz profile/media refresh must not restore duplicate player castbars")
end
mockQuartz:EnableModule("Player")
assert(not quartzPlayer.enabled, "a direct runtime re-enable must not restore the duplicate Quartz castbar")
quartzPlayer:ApplySettings()
assert(not CastingBarFrame:IsShown() and next(CastingBarFrame.events) == nil,
    "a direct Quartz Player setting must not restore the duplicate native castbar")
''')

lua = session()
lua.execute(r'''
local c = cast("Гроза", 10, 51, "player", true)
stop(c.name,51,true)
dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), "SPELL_INTERRUPT", "ENEMY", "Первый", 0,
    "PLAYER", "Игрок", 0, 1766, "Пинок", 1, 16914, c.name, 1)
assert(bar.finishReason == "interrupted" and bar.nameText.text:find("Первый",1,true),
    "STOP before the interrupt log cannot mark an interrupted channel as successful")
dispatch("UNIT_SPELLCAST_INTERRUPTED", "player", c.name, "", 51)
assert(bar.nameText.text:find("Первый",1,true))
advance_time(1.1)
c = cast("Новый каст", 3, 52)
dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), "SPELL_INTERRUPT", "ENEMY", "Второй", 0,
    "PLAYER", "Игрок", 0, 1766, "Пинок", 1, 123, c.name, 1)
activeCasts.player = nil
dispatch("UNIT_SPELLCAST_INTERRUPTED", "player", c.name, "", 52)
assert(bar.nameText.text:find("Второй",1,true), "log before unit interruption must preserve its source")
''')

lua = session()
lua.execute(r'''
local c = cast("Гроза", 10, 61, "player", true)
advance_time(1)
activeChannels.player = nil
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE", "player", c.name, "", 61)
assert(bar:IsVisible() and bar.castID == 61, "one missing channel snapshot must not erase its identity")
c.finish = c.finish+2
activeChannels.player = c
dispatch("UNIT_SPELLCAST_CHANNEL_UPDATE", "player", c.name, "", 61)
assert(bar.endTime == c.finish and bar.state == "channel")
stop(c.name,61,true)
advance_time(.9)
dispatch("UNIT_SPELLCAST_SENT", "player", "Следующий каст", "", "Цель")
advance_time(.2)
cast("Следующий каст", 2, 62)
assert(close(bar.latencyFraction, .1), "fade cleanup must not consume SENT for the next cast")
check_lag_bounds(219.6, 244)
''')

print("PASS: Lua 5.1; player cast/channel timing, latency spans/reuse, ticks, interruption ordering/IDs, preview, restore, native replacement and vehicle.")
