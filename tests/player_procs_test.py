"""Class aura filtering and panel lifecycle through the actual Lua 5.1 addon."""
from unit_frames_config_test import new_session, finish_loading


def session(class_name="DRUID", initial=""):
    lua = new_session()
    lua.globals().proc_class = class_name
    lua.execute(r'''
units.player.class = proc_class
units.player.guid = "PLAYER"
auras = {}
function UnitBuff(unit, index)
    assert(unit == "player", "class procs must only read the player")
    local a = auras[index]
    if a then return a.name or "Same localized name", "", a.icon or "proc-icon", a.count or 0,
        nil, a.duration, a.expires, a.caster, false, false, a.id end
end
function aura(id, seconds, caster, count)
    return {id=id, duration=seconds, expires=GetTime()+seconds, caster=caster or "player", count=count}
end
''')
    lua.execute(initial)
    finish_loading(lua)
    lua.execute(r'''
procs = assert(panel("player").procs, "the chosen class proc panel must exist")
function shown_ids(...)
    local wanted = {...}
    assert(procs:IsShown() == (#wanted > 0), "empty class panel must hide")
    for i, id in ipairs(wanted) do
        local icon = assert(procs.icons[i])
        assert(icon:IsShown() and icon.spellID == id, "unexpected class proc or priority")
    end
    for i=#wanted+1,#procs.icons do assert(not procs.icons[i]:IsShown(), "stale icon") end
end
''')
    return lua


# Catches name-based/category guesses, foreign casters, incorrect class and item leakage.
lua = session(initial=r'''
auras = {aura(16870,8), aura(71644,20), aura(48518,15), aura(48517,15),
    aura(16886,3,"party1"), aura(12536,10), aura(48469,3600), aura(54758,12)}
''')
lua.execute(r'''
shown_ids(48517,48518,16870)
assert(procs:GetParent() == panel("player") and not procs.mouse)
assert(not panel("player").castBar:IsShown() and procs:IsVisible(), "procs must survive gaps between casts")
assert(procs.icons[1]:GetWidth() == 40 and procs.icons[3]:GetWidth() == 30)
local _,_,_,firstX = procs.icons[1]:GetPoint()
assert(firstX==81, "mixed visible group must be centered in the 280-unit area")
assert(procs.icons[1].timeText.text == "15" and procs.icons[3].timeText.text == "8.0")
local p,r,a,x,y = procs:GetPoint()
assert(p == "BOTTOMLEFT" and r == panel("player").castBar.iconFrame and a == "TOPLEFT" and x == 0 and y == 16)
assert(procs:GetWidth() == 280)
assert(procs.icons[1].timeText:GetPoint() == "CENTER")
assert(procs.icons[1].glow[1]:IsShown() and not procs.icons[3].glow[1]:IsShown())
local gold=procs.icons[1].glow[1]
assert(gold.color[1]>.95 and gold.color[2]>.75 and gold.color[2]<.9 and gold.color[3]<.5,
    "important class procs must share the gold halo")
assert(gold:GetAlpha()>=.5,"class proc halo must be stronger")
local _,_,_,glowX,glowY=gold:GetPoint()
assert(glowX<=-6 and glowY>=6,"the stronger halo must extend beyond the old four-unit outline")
local count = created_frame_count()
auras[1].count = 3; auras[1].expires = GetTime()+6
dispatch("UNIT_AURA", "player")
shown_ids(48517,48518,16870)
assert(procs.icons[3].countText.text == "3")
advance_time(.2)
assert(procs.icons[3].timeText.text == "5.8")
-- Foreign aura events do not rescan or overwrite the player's confirmed snapshot.
auras = {}; dispatch("UNIT_AURA", "target"); shown_ids(48517,48518,16870)
dispatch("UNIT_AURA", "player"); shown_ids()
auras = {aura(16870,2)}; dispatch("UNIT_AURA", "player")
shown_ids(16870)
local _,_,_,singleX = procs.icons[1]:GetPoint()
assert(singleX+procs.icons[1]:GetWidth()/2==140, "one proc must sit exactly on the center")
assert(not procs.icons[1].glow[1]:IsShown() and procs.icons[1].countText.text == "")
advance_time(2.1); shown_ids()
auras = {aura(53199,10)}; dispatch("UNIT_AURA", "player"); shown_ids(53199)
assert(created_frame_count() == count, "icons must be reused")
''')

# IDs with shared names, rank aliases, unknown source, passive and malformed timers.
lua = session("MAGE")
lua.execute(r'''
auras = {aura(44544,15,"player",2), aura(74396,15), aura(57761,10), aura(12536,8),
    {id=48108,duration=10,expires=GetTime()+10}, aura(44543,0), aura(59626,35)}
dispatch("UNIT_AURA", "player"); shown_ids(57761,44544,12536)
assert(procs.icons[2].countText.text == "2")
local count = created_frame_count()
auras = {{id=44544,duration=10,expires=0/0,caster="player"},
    {id=48108,duration=math.huge,expires=math.huge,caster="player"},
    {id=12536,duration=0,expires=0,caster="player"}}
dispatch("UNIT_AURA", "player"); shown_ids()
combat = true
auras = {aura(48108,15)}; dispatch("UNIT_AURA", "player"); shown_ids(48108)
assert(created_frame_count() == count)
combat = false
run_slash("config on"); assert(procs:IsShown())
local sample = procs.icons[1].timeText.text
advance_time(20); assert(procs.icons[1].timeText.text == sample, "preview must stay readable")
auras = {aura(12536,9)}; dispatch("UNIT_AURA", "player")
run_slash("config off"); shown_ids(12536)
setVehicleUI(true); assert(not procs:IsVisible(), "player procs must not become vehicle buffs")
setVehicleUI(false); assert(procs:IsVisible())
dispatch("PLAYER_LEAVING_WORLD"); shown_ids()
auras = {aura(44544,12)}; dispatch("PLAYER_ENTERING_WORLD"); shown_ids(44544)
units.player.dead = true; dispatch("PLAYER_DEAD"); shown_ids()
units.player.dead = nil; dispatch("PLAYER_ALIVE"); shown_ids(44544)
''')

for class_name, proc_id in (("DEATHKNIGHT",51124), ("HUNTER",56453), ("PALADIN",59578),
                           ("PRIEST",33151), ("SHAMAN",53817), ("WARLOCK",17941), ("WARRIOR",46916)):
    lua = session(class_name)
    lua.globals().known_proc = proc_id
    lua.execute('auras = {aura(known_proc,10), aura(48517,15)}; dispatch("UNIT_AURA","player"); shown_ids(known_proc)')

lua = session("WARLOCK")
lua.execute(r'''
auras = {aura(63321,40),aura(63243,10),aura(17941,10),aura(47383,10),aura(64368,10),
    aura(47283,10),aura(63165,10),aura(34936,10),aura(54274,10)}
dispatch("UNIT_AURA","player")
shown_ids(54274,34936,63165,47283,47383,17941,64368,63243,63321)
local expectedX = {10,54,98,142,186,230,91,125,159}
for i,x in ipairs(expectedX) do
    local p,r,a,actualX,y = procs.icons[i]:GetPoint()
    assert(p=="BOTTOMLEFT" and r==procs and a=="BOTTOMLEFT" and actualX==x and y==(i<=6 and 0 or 44),
        "every enlarged row must center independently and preserve four-unit gaps")
end
assert(procs:GetHeight()==74, "overflow must grow upwards without moving the castbar")
''')

lua = session()
lua.execute(r'''
for _,id in ipairs({48505,53199,53200,53201}) do
    auras={aura(id,10)}; dispatch("UNIT_AURA","player"); shown_ids(id)
end
''')

print("PASS: Lua 5.1; class-only IDs/source, priority, aliases, timers/stacks, layout, all Starfall ranks and lifecycle.")
