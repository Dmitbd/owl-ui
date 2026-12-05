"""Target aura ownership, important states, ordering, clocks and separate row geometry."""
from unit_frames_config_test import new_session, finish_loading


def session(initial=""):
    lua = new_session()
    lua.execute(r'''
units.player.guid="PLAYER"
units.target={hp=100,max=100,reaction=2,name="Boss",level=83,guid="TARGET-A",
    powerType=0,powerToken="MANA",power=100,maxPower=100}
targetBuffs,targetDebuffs={},{}
function aura(id,seconds,caster,count)
    return {id=id,duration=seconds,expires=seconds>0 and GetTime()+seconds or 0,
        caster=caster,count=count or 0,name="Same localized name",texture="target-icon"}
end
function read(a)
    if a then return a.name,"",a.texture,a.count,a.kind,a.duration,a.expires,a.caster,false,false,a.id end
end
function UnitBuff(unit,index)
    if unit=="player" then return end
    assert(unit=="target", "target panel cannot read unrelated units")
    return read(targetBuffs[index])
end
function UnitDebuff(unit,index)
    assert(unit=="target")
    if raceTarget and index==2 then
        raceTarget=nil; units.target.guid="TARGET-CHANGED"; targetBuffs,targetDebuffs={},{}
    end
    return read(targetDebuffs[index])
end
''')
    lua.execute(initial)
    finish_loading(lua)
    lua.execute(r'''
buffRow=assert(panel("target").buffs,"important target buffs must have a separate row")
debuffRow=assert(panel("target").debuffs,"own target debuffs must have a separate row")
function ids(row,...)
    local want={...}
    assert(row:IsShown()==(#want>0),"empty target row must hide")
    for i,id in ipairs(want) do
        assert(row.icons[i]:IsShown() and row.icons[i].spellID==id,"target aura filter/order")
        assert(not row.icons[i].glow[1]:IsShown(),"target auras do not acquire player proc glow")
    end
    for i=#want+1,#row.icons do assert(not row.icons[i]:IsShown(),"stale target aura") end
end
''')
    return lua


lua=session(r'''
targetBuffs={aura(26662,20,"target"),aura(48469,3600,"party1"),aura(72143,15,"target")}
targetDebuffs={aura(770,300,"player"),aura(48463,12,"party1"),aura(48463,12,"player",2),
    aura(22959,30,"party1"),aura(53338,300,"party1"),aura(48468,12,"player"),
    aura(16857,300,"party2"),aura(900001,12,"party1"),aura(48463,12,nil),
    aura(999777,0,"player"),aura(69127,0,nil)}
''')
lua.execute(r'''
ids(buffRow,26662,72143,69127)
ids(debuffRow,48463,48468,770,999777,53338,16857,22959)
assert(buffRow:GetParent()==panel("target") and debuffRow:GetParent()==panel("target"))
assert(not buffRow.mouse and not debuffRow.mouse)
local p,r,a,x,y=buffRow:GetPoint()
assert(p=="BOTTOMLEFT" and r==panel("target") and a=="TOPLEFT" and x==0 and y==26)
local _,r,a,x,y=debuffRow:GetPoint()
assert(r==panel("player").procs and a=="BOTTOMLEFT" and x==300 and y==0,
    "target debuffs must stay at the player proc baseline and target HP left edge")
local expectedX={0,44,88,132,176,210,244}
for i,x in ipairs(expectedX) do
    local _,_,_,actualX,y=debuffRow.icons[i]:GetPoint()
    assert(actualX==x and y==0)
    assert(debuffRow.icons[i]:GetWidth()==(i<=4 and 40 or 30))
end
local _,_,_,firstX=buffRow.icons[1]:GetPoint()
local _,_,_,lastX=buffRow.icons[3]:GetPoint()
assert(firstX==152 and lastX+40==280,"short buff row must end on the HP right edge")
assert(debuffRow.icons[1].timeText.text=="12" and debuffRow.icons[1].countText.text=="2")
assert(debuffRow.icons[4].timeText.text=="" and buffRow.icons[3].timeText.text=="",
    "permanent auras must not invent a timer")
local objects=created_frame_count()
-- Stable order even when the API reorders slots and a long aura approaches expiry.
targetDebuffs[1].expires=GetTime()+4
targetDebuffs[3].count=3
targetDebuffs[3],targetDebuffs[6]=targetDebuffs[6],targetDebuffs[3]
dispatch("UNIT_AURA","target")
ids(debuffRow,48463,48468,770,999777,53338,16857,22959)
assert(debuffRow.icons[1].countText.text=="3")
advance_time(.2); assert(debuffRow.icons[3].timeText.text=="3.8")
-- Other unit aura events must not overwrite this target snapshot.
targetDebuffs={}; dispatch("UNIT_AURA","focus")
ids(debuffRow,48463,48468,770,999777,53338,16857,22959)
dispatch("UNIT_AURA","target"); ids(debuffRow)
targetBuffs={}; dispatch("UNIT_AURA","target"); ids(buffRow)
assert(created_frame_count()==objects,"refresh/removal must reuse aura icons")
''')

lua=session()
lua.execute(r'''
-- Unknown enrage-type buff is meaningful; ordinary unknown buffs are filtered.
targetBuffs={aura(99001,10,"target"),aura(99002,10,"target")}; targetBuffs[1].kind="Enrage"
dispatch("UNIT_AURA","target"); ids(buffRow,99001)
targetBuffs={}
for i=1,8 do targetBuffs[i]=aura(99000+i,10,"target"); targetBuffs[i].kind="Enrage" end
dispatch("UNIT_AURA","target")
ids(buffRow,99001,99002,99003,99004,99005,99006,99007,99008)
local _,_,_,firstX,y=buffRow.icons[1]:GetPoint()
local _,_,_,lastX,lastY=buffRow.icons[8]:GetPoint()
assert(firstX==0 and y==0 and lastX==308 and lastY==0 and lastX+40==348,
    "overflow must extend right in one row, never left or upward")
advance_time(10.1); ids(buffRow)
-- Missing source cannot make a large own icon; only explicit shared IDs may be small.
targetDebuffs={aura(48463,10,nil),aura(48468,10,"pet"),aura(1130,300,nil)}
dispatch("UNIT_AURA","target"); ids(debuffRow,1130)
assert(debuffRow.icons[1]:GetWidth()==30)
targetDebuffs={aura(770,300,"player")}; dispatch("UNIT_AURA","target"); ids(debuffRow,770)
units.target.guid="TARGET-B"; targetBuffs,targetDebuffs={},{}
dispatch("PLAYER_TARGET_CHANGED"); ids(buffRow); ids(debuffRow)
targetDebuffs={aura(48463,12,"player")}; dispatch("UNIT_AURA","target"); ids(debuffRow,48463)
raceTarget=true; dispatch("UNIT_AURA","target"); ids(buffRow); ids(debuffRow)
advance_time(.2); ids(debuffRow)
''')

lua=session()
lua.execute(r'''
targetDebuffs={aura(48463,12,"player")}; dispatch("UNIT_AURA","target")
combat=true; targetBuffs={aura(26662,15,"target")}; dispatch("UNIT_AURA","target")
ids(buffRow,26662); ids(debuffRow,48463)
units.target=nil; dispatch("PLAYER_TARGET_CHANGED"); ids(buffRow); ids(debuffRow)
combat=false; dispatch("PLAYER_REGEN_ENABLED")
local objects=created_frame_count()
run_slash("config on"); assert(buffRow:IsVisible() and debuffRow:IsVisible())
local frozen=debuffRow.icons[1].timeText.text
advance_time(20); assert(debuffRow.icons[1].timeText.text==frozen)
run_slash("config off"); ids(buffRow); ids(debuffRow)
assert(created_frame_count()==objects,"preview must reuse initialized target aura objects")
units.target={hp=100,max=100,reaction=2,name="Boss",level=83,guid="TARGET-C",
    powerType=0,powerToken="MANA",power=100,maxPower=100}
targetBuffs={aura(26662,10,"target")}; targetDebuffs={aura(48463,12,"player")}
dispatch("PLAYER_TARGET_CHANGED"); ids(buffRow,26662); ids(debuffRow,48463)
dispatch("PLAYER_LEAVING_WORLD"); ids(buffRow); ids(debuffRow)
dispatch("PLAYER_ENTERING_WORLD"); ids(buffRow,26662); ids(debuffRow,48463)
units.target.dead=true; dispatch("UNIT_HEALTH","target"); ids(buffRow); ids(debuffRow)
''')

lua=session()
lua.execute(r'''
-- Old-client boolean APIs may expose a truthy 1 rather than the Lua true value.
local isUnit=UnitIsUnit
function UnitIsUnit(a,b) return isUnit(a,b) and 1 or nil end
units.party1=units.player
targetDebuffs={aura(48463,12,"party1")}
dispatch("UNIT_AURA","target"); ids(debuffRow,48463)
assert(debuffRow.icons[1]:GetWidth()==40,"a player alias must retain own-aura size")
''')

# A talent proc appearing first, or refreshing, must not push a main effect behind it.
# IDs are actual debuff IDs; learned talent IDs are deliberately not used here.
for class_name, main, secondary in (
    ("DRUID", (48463,48468), (60431,60432,60433,58179,58180,58181)),
    ("WARRIOR", (47465,47486), (12721,30069,30070,46856,46857)),
    ("MAGE", (55360,42891), (12654,22959,12579)),
    ("PRIEST", (48125,48160), (33196,33197,33198,48301)),
    ("WARLOCK", (47813,47843), (17800,32391)),
    ("DEATHKNIGHT", (55095,55078), (50508,50509,50510,51726,51734,51735)),
    ("HUNTER", (49001,63672), (63468,)),
    ("PALADIN", (31803,20186), (61840,21183,54498,54499,68055,67,26017)),
    ("ROGUE", (57970,48672), (58684,58683)),
    ("SHAMAN", (49233,17364), (63685,)),
):
    lua=session()
    lua.globals().main1, lua.globals().main2=main
    lua.globals().proc_class=class_name
    lua.globals().secondary_ids=lua.table_from(secondary)
    lua.execute(r'''
units.player.class=proc_class
targetDebuffs={}
for _,id in ipairs(secondary_ids) do targetDebuffs[#targetDebuffs+1]=aura(id,12,"player") end
targetDebuffs[#targetDebuffs+1]=aura(main1,120,"player")
targetDebuffs[#targetDebuffs+1]=aura(main2,10,"player")
dispatch("UNIT_AURA","target")
local want={main2,main1}
for _,id in ipairs(secondary_ids) do want[#want+1]=id end
ids(debuffRow,unpack(want))
targetDebuffs[1].expires=GetTime()+10
dispatch("UNIT_AURA","target"); advance_time(.2)
ids(debuffRow,unpack(want))
assert(debuffRow.icons[1]:GetWidth()==40 and debuffRow.icons[3]:GetWidth()==30,
    "main own effects are large and secondary talent effects are small")
''')

lua=session()
lua.execute(r'''
targetDebuffs={aura(60433,12,"player"),aura(900123,10,"player"),aura(48463,12,"player"),
    aura(770,300,"party1"),aura(12654,4,"party1")}
dispatch("UNIT_AURA","target"); ids(debuffRow,900123,48463,60433,770)
assert(debuffRow.icons[3]:GetWidth()==30,"own secondary effects use the reduced cell size")
assert(debuffRow.icons[4]:GetWidth()==30,"all own effects stay before any foreign shared effect")
''')

print("PASS: Lua 5.1; target aura filters/lifecycle, geometry and main-before-secondary priority for all ten classes.")
