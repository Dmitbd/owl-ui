"""Equipped proc duration -> measured ICD/native CD, without class aura leakage."""
from unit_frames_config_test import new_session, finish_loading


def session(saved=""):
    lua = new_session()
    lua.execute(r'''
units.player.guid = "PLAYER"
equipped = {[13]={id=50348}, [14]={id=50360}, [11]={id=50398},
    [15]={id=999,enchant=3722}, [10]={id=888,enchant=3604,spell=54758}}
auras = {}
function GetInventoryItemLink(unit,slot)
    assert(unit == "player")
    local e = equipped[slot]
    return e and ("item:"..e.id..":"..(e.enchant or 0)..":0:0:0:0")
end
function GetInventoryItemTexture(unit,slot) return equipped[slot] and "item-icon" end
function GetInventoryItemCooldown(unit,slot)
    local e = equipped[slot]
    return e and e.start or 0, e and e.duration or 0, e and e.duration and 1 or 0
end
function GetItemSpell(id)
    for _,e in pairs(equipped) do
        if e.id == id and not e.uncached and (e.spell or e.useName) then return e.useName or "Item use",e.spell end
    end
end
function UnitBuff(unit,index)
    assert(unit == "player")
    local a = auras[index]
    if a then return a.name or "buff", "", "buff-icon", a.count or 0, nil,
        a.duration, a.expires, a.caster, false, false, a.id end
end
function aura(id,seconds,caster)
    return {id=id,duration=seconds,expires=GetTime()+seconds,caster=caster}
end
function proc(id,event,source,dest)
    dispatch("COMBAT_LOG_EVENT_UNFILTERED", GetTime(), event or "SPELL_AURA_APPLIED",
        source or "PLAYER", "source", 0, dest or "PLAYER", "dest", 0, id, "proc", 1, "BUFF")
end
''')
    lua.execute(saved)
    finish_loading(lua)
    lua.execute(r'''
gear = assert(panel("player").equipmentProcs, "the equipment proc section must exist")
function icons(...)
    local want = {...}
    assert(gear:IsShown() == (#want>0), "empty equipment section must hide")
    for i, size in ipairs(want) do
        assert(gear.icons[i]:IsShown() and gear.icons[i]:GetWidth()==size, "wrong equipment state/size/order")
        assert(gear.icons[i].glow[1]:IsShown()==(gear.icons[i].ready==true or gear.icons[i].large==true), "active and ready gear states glow; running cooldowns stay plain")
        if gear.icons[i].ready or gear.icons[i].large then
            local glow=gear.icons[i].glow[1]
            assert(glow.color[1]>.95 and glow.color[2]>.75 and glow.color[2]<.9 and glow.color[3]<.5,
                "proc and readiness halos must use the shared gold color")
            assert(glow:GetAlpha()>=.5,"gold halo must be stronger than the old subtle effect")
        end
        if gear.icons[i].ready then assert(size==30 and gear.icons[i].timeText.text=="", "ready gear keeps a small icon without a timer") end
    end
    for i=#want+1,#gear.icons do assert(not gear.icons[i]:IsShown(), "duplicate or stale equipment icon") end
end
''')
    return lua


for kind in ('item', 'enchant'):
    lua=session('equipped={[15]={id=999,enchant=3722}}; OwlUnitFramesDB={customEquipment={["item:999"]={kind="item",itemID=999,auraID=99001},["enchant:3722"]={kind="enchant",itemID=999,enchantID=3722,auraID=55637}}}')
    lua.globals().deletedKind=kind
    lua.execute(r'''
proc(99001); proc(55637)
local survivor=deletedKind=="item" and "enchant:15:999:3722" or "item:15:999"
local deadline=OwlUnitFramesDB.gearCooldowns[survivor].expires
OwlUIEquipmentOptions:Show()
OwlUIEquipmentOptions.rows[deletedKind=="item" and 2 or 1].deleteButton:OnClick()
assert(OwlUnitFramesDB.gearCooldowns[survivor] and OwlUnitFramesDB.gearCooldowns[survivor].expires==deadline,
    "deleting an item/enchant record must preserve the independent effect on the same gear")
''')

for nativePeriod in (0,30):
    lua=session('equipped={}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraID=99001}}}')
    lua.globals().nativePeriod=nativePeriod
    lua.execute(r'''
equipped[13]={id=9001,spell=99002,uncached=true}; dispatch("PLAYER_EQUIPMENT_CHANGED",13,true)
assert(gear.icons[1].timeText.text=="45")
advance_time(10); equipped[13].uncached=nil; equipped[13].start=GetTime(); equipped[13].duration=nativePeriod
dispatch("UNIT_AURA","player"); CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(not OwlUnitFramesDB.gearCooldowns["item:13:9001"],"late on-use metadata must discard the passive equip estimate")
assert(gear.icons[1].timeText.text==(nativePeriod==0 and "" or "30") and gear.icons[1].ready==(nativePeriod==0))
assert(CharacterTrinket0SlotCooldown.cooldownDuration==nativePeriod)
''')

lua=session('equipped={[13]={id=9001,spell=99002,uncached=true}}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraID=99001}}}')
lua.execute(r'''
proc(99001); assert(OwlUnitFramesDB.gearCooldowns["item:13:9001"].duration==45)
equipped[13].uncached=nil; dispatch("UNIT_AURA","player")
assert(not OwlUnitFramesDB.gearCooldowns["item:13:9001"],
    "late on-use metadata must also discard a speculative passive proc timer")
''')

lua=session('equipped={[13]={id=50360,spell=99002,uncached=true}}; OwlUnitFramesDB={customEquipment={["item:50360"]={kind="item",itemID=50360,auraID=71605}}}')
lua.execute(r'''
proc(71605); local deadline=OwlUnitFramesDB.gearCooldowns["item:13:50360"].expires
equipped[13].uncached=nil; dispatch("UNIT_AURA","player")
assert(OwlUnitFramesDB.gearCooldowns["item:13:50360"].expires==deadline,
    "on-use metadata must preserve a confirmed catalogue proc ICD")
''')

for late in (False,True):
    lua=session('equipped={[13]={id=9001},[14]={id=9002,useName="Shared effect",uncached='+str(late).lower()+'}}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraName="Shared effect"}}}')
    lua.execute(r'''
equipped[14].uncached=nil; equipped[14].start=GetTime(); equipped[14].duration=120
auras={aura(99001,10,"player")}; auras[1].name="Shared effect"; dispatch("UNIT_AURA","player")
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_AURA_APPLIED","PLAYER","me",0,"PLAYER","me",0,99001,"Shared effect",1,"BUFF")
assert(not OwlUnitFramesDB.gearCooldowns["item:13:9001"],"a native name-only use effect must not start another item's manual ICD")
assert(gear.icons[1].sourceKey:match("^ambiguous:"),"name-only source collisions must be a shared effect")
auras={}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].slot==14 and gear.icons[1].timeText.text=="120")
''')

for field in ('auraID=71605', 'auraName="Known proc"'):
    lua = session('equipped={[13]={id=50360}}; OwlUnitFramesDB={customEquipment={["item:50360"]={kind="item",itemID=50360,'+field+'}}}')
    lua.execute(r'''
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_AURA_APPLIED","PLAYER","me",0,"PLAYER","me",0,71605,"Known proc",1,"BUFF")
local saved=assert(OwlUnitFramesDB.gearCooldowns["item:13:50360"],"manual ID/name must preserve the catalog ICD")
assert(saved.expires-time()==100,"known duration must win over the 45s fallback")
CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownDuration==100 and CharacterTrinket0SlotCooldown:IsShown(),
    "PaperDoll must restore and show our ICD after the native update hides an unused item cooldown")
''')

lua = session('equipped={[13]={id=9002,spell=99002,start=GetTime(),duration=30}}; OwlUnitFramesDB={customEquipment={["item:9002"]={kind="item",itemID=9002,auraID=71644}}}')
lua.execute(r'''
proc(71644)
assert(not next(OwlUnitFramesDB.gearCooldowns),"native on-use items must not receive a synthetic passive ICD")
CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownDuration==30)
''')

lua = session('equipped={[13]={id=50360}}')
lua.execute(r'''
proc(71605); advance_time(10)
auras={aura(71605,10,"player")}; auras[1].name="Known proc"; dispatch("UNIT_AURA","player")
function GetItemInfo(id) return "Known item","item:50360:0:0:0:0:0",4,80,80,"Armor","",1,"INVTYPE_TRINKET","item-icon" end
local deadline=OwlUnitFramesDB.gearCooldowns["item:13:50360"].expires
OwlUIEquipmentOptions.itemInput:SetText("50360"); OwlUIEquipmentOptions.auraInput:SetText("Known proc")
OwlUIEquipmentOptions.addButton:OnClick()
assert(OwlUnitFramesDB.gearCooldowns["item:13:50360"] and OwlUnitFramesDB.gearCooldowns["item:13:50360"].expires==deadline,
    "adding an equivalent manual name must preserve an already running item ICD")
''')

lua = session('equipped={[13]={id=50348}}')
lua.execute(r'''
function emptyProc(source,dest,event,kind)
    dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),event or "SPELL_AURA_APPLIED",source,"source",0,dest,"dest",0,71644,"proc",1,kind or "BUFF")
end
emptyProc("OTHER","PLAYER"); emptyProc(nil,"OTHER"); emptyProc(nil,"PLAYER","SPELL_DAMAGE")
emptyProc(nil,"PLAYER","SPELL_AURA_APPLIED","DEBUFF")
assert(not next(OwlUnitFramesDB.gearCooldowns),"foreign events and debuffs cannot start our ICD")
emptyProc(nil,"PLAYER")
local saved=assert(OwlUnitFramesDB.gearCooldowns["item:13:50348"],"a unique own buff can have an empty source")
assert(saved.expires-time()==45)
advance_time(3); emptyProc(nil,"PLAYER")
assert(OwlUnitFramesDB.gearCooldowns["item:13:50348"].expires==saved.expires,"duplicate events must not restart ICD")
''')

lua = session('equipped={}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraName="Starlight"}}}')
lua.execute(r'''
equipped[13]={id=9001}; dispatch("UNIT_INVENTORY_CHANGED","player")
dispatch("PLAYER_EQUIPMENT_CHANGED",13,true); icons(30)
assert(gear.icons[1].timeText.text=="45" and not gear.icons[1].ready,"equipping starts the default passive delay")
CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownDuration==45)
local deadline=OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires
advance_time(10); dispatch("UNIT_INVENTORY_CHANGED","player"); dispatch("PLAYER_EQUIPMENT_CHANGED",13,true)
run_slash("config on"); run_slash("config off"); dispatch("PLAYER_ENTERING_WORLD")
assert(OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires==deadline,"refreshes and reopening must not restart equip delay")
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_AURA_APPLIED",nil,nil,0,"PLAYER","me",0,99001,"Starlight",1,"BUFF")
assert(OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires==time()+45,"a real proc replaces the initial equip estimate")
auras={aura(99001,5,"player")}; auras[1].name="Starlight"; dispatch("UNIT_AURA","player"); icons(40)
advance_time(6); auras={}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].timeText.text=="39")
PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownStart==10,"native refresh must restore our proc's start")
advance_time(40); icons(30)
assert(gear.icons[1].ready and gear.icons[1].glow[1]:IsShown())
assert(CharacterTrinket0SlotCooldown.cooldownDuration==0,"completed slot timer must clear")
equipped[13]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",13,false); icons()
''')

lua = session(r'''equipped={[13]={id=9001}}; OwlUnitFramesDB={
customEquipment={["item:9001"]={kind="item",itemID=9001,auraID=99001}},
gearCooldowns={["item:13:9001"]={expires=1800000020,duration=45,cause="equip"}}}''')
lua.execute(r'''
icons(30); assert(gear.icons[1].timeText.text=="20","reload must restore the remaining time, not restart 45s")
CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownStart==-25 and CharacterTrinket0SlotCooldown.cooldownDuration==45)
''')

lua = session('equipped={[13]={id=9001}}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraID=99001}}}')
lua.execute(r'''
proc(99001)
local deadline=OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires
advance_time(10); equipped[14]={id=9001}; dispatch("PLAYER_EQUIPMENT_CHANGED",14,true)
assert(OwlUnitFramesDB.gearCooldowns["item:13:9001"] and OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires==deadline,
    "a newly ambiguous effect must preserve the previously confirmed item cooldown")
proc(99001)
assert(not OwlUnitFramesDB.gearCooldowns["item:14:9001"] and OwlUnitFramesDB.gearCooldowns["item:13:9001"].expires==deadline,
    "ambiguous procs must not extend or attribute an individual ICD")
equipped[14]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",14,false); icons(30)
assert(gear.icons[1].timeText.text=="35")
''')

lua = session('equipped={[13]={id=9001}}; OwlUnitFramesDB={customEquipment={["item:9001"]={kind="item",itemID=9001,auraID=99001}}}')
lua.execute(r'''
proc(99001)
equipped[13].start=GetTime(); equipped[13].duration=90
dispatch("UNIT_INVENTORY_CHANGED","player"); CharacterFrame:Show(); PaperDollItemSlotButton_Update(CharacterTrinket0Slot)
assert(CharacterTrinket0SlotCooldown.cooldownDuration==90,"our 45s estimate must not shorten a longer API cooldown")
equipped[13]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",13,false)
assert(not CharacterTrinket0SlotCooldown:IsShown(),"unequipping must clear the old slot indicator")
OwlUIEquipmentOptions:Show(); OwlUIEquipmentOptions.rows[1].deleteButton:OnClick()
assert(not OwlUnitFramesDB.gearCooldowns["item:13:9001"],"deleting a custom item must clear its retained unequipped timer")
equipped[13]={id=9001}; dispatch("PLAYER_EQUIPMENT_CHANGED",13,true); icons()
''')

lua = session()
lua.execute(r'''
icons()
assert(gear:GetParent() == panel("player") and not gear.mouse)
local p,r,a,x,y = gear:GetPoint()
assert(p=="BOTTOMRIGHT" and r==panel("player").procs and a=="BOTTOMLEFT" and x==-20 and y==0,
    "equipment right boundary must align with the player's HP right boundary")
-- Proc is active in one large icon, never duplicated as an ICD icon beside it.
auras = {aura(71644,20,"player"),aura(48517,15,"player")}
proc(71644); dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].spellID==71644 and gear.icons[1].timeText.text=="20")
local epochEnd = OwlUnitFramesDB.gearCooldowns[gear.icons[1].sourceKey].expires
advance_time(10); proc(71644,"SPELL_AURA_REFRESH")
assert(OwlUnitFramesDB.gearCooldowns[gear.icons[1].sourceKey].expires==epochEnd, "dose/refresh must not restart ICD")
auras = {}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].timeText.text=="35")
advance_time(36); icons(30)
assert(gear.icons[1].ready and gear.icons[1].timeText.text=="", "expired ICD must remain visible as ready")
-- Trinket, ring and cloak enchant are validated against actually equipped sources.
auras = {aura(72416,10),aura(55637,15)}
proc(72416); proc(55637); dispatch("UNIT_AURA","player"); icons(40,40,30)
auras = {}; dispatch("UNIT_AURA","player"); icons(30,30,30)
equipped[11]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",11); icons(30,30)
-- Real item-use cooldown and engineering aura; no guessed ICD duration.
equipped[10].start=GetTime(); equipped[10].duration=60
auras = {aura(54758,12,"player")}; dispatch("UNIT_AURA","player"); icons(40,30,30)
advance_time(13); auras={}; dispatch("UNIT_AURA","player"); icons(30,30,30)
assert(gear.icons[1].slot==13 and gear.icons[1].ready)
assert(gear.icons[2].slot==15 and gear.icons[2].timeText.text=="32")
assert(gear.icons[3].slot==10 and gear.icons[3].timeText.text=="47", "cooldowns must sort by remaining time")
-- Actual proc can occur on another target (damage/heal); only own source qualifies.
proc(71605,"SPELL_AURA_REMOVED"); assert(not OwlUnitFramesDB.gearCooldowns["item:14:50360"])
proc(71605,"SPELL_DAMAGE","OTHER","PLAYER"); icons(30,30,30)
proc(71605,"SPELL_DAMAGE","PLAYER","ENEMY"); icons(30,30,30,30)
local found=false
for _,i in ipairs(gear.icons) do if i:IsShown() and i.slot==14 then assert(i.timeText.text=="100"); found=true end end
assert(found)
-- No item-class cross-contamination or phantom CD on merely loading a buff mid-proc.
auras = {aura(71644,20,"party1")}; dispatch("UNIT_AURA","player"); icons(30,30,30,30)
run_slash("config on"); icons(40,30,30)
run_slash("config off"); icons(30,30,30,30)
setVehicleUI(true); assert(not gear:IsVisible()); setVehicleUI(false)
dispatch("PLAYER_LEAVING_WORLD"); icons()
dispatch("PLAYER_ENTERING_WORLD"); icons(30,30,30,30)
equipped={}; dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons()
''')

lua = session()
lua.execute(r'''
proc(71644)
local first = OwlUnitFramesDB.gearCooldowns["item:13:50348"].expires
advance_time(46); proc(71644,"SPELL_AURA_REFRESH")
assert(OwlUnitFramesDB.gearCooldowns["item:13:50348"].expires==first, "a refresh after ICD expiry is not a new proc")
''')

lua = session()
lua.execute(r'''
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_AURA_APPLIED",
    nil,nil,0,"PLAYER","me",0,71644,"proc",1,"BUFF")
assert(OwlUnitFramesDB.gearCooldowns["item:13:50348"], "an unambiguous own BUFF may have an empty source")
''')

lua = session()
lua.execute(r'''
equipped = {[16]={id=1000,enchant=3790}}
dispatch("PLAYER_EQUIPMENT_CHANGED",16); proc(59626)
equipped[17]={id=1001,enchant=3790}
auras={aura(59626,10,"player")}; dispatch("PLAYER_EQUIPMENT_CHANGED",17)
icons(40)
auras={}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].timeText.text=="35","a second weapon must not erase the first weapon's confirmed ICD")
''')

for enchant, spell in ((3789,59620),(2673,28093)):
    lua = session()
    lua.globals().enchant_id = enchant
    lua.globals().proc_spell = spell
    lua.execute(r'''
equipped = {[16]={id=1000,enchant=enchant_id}}
auras={aura(proc_spell,15,"player")}
dispatch("PLAYER_EQUIPMENT_CHANGED",16); icons(40)
proc(proc_spell); auras={}; dispatch("UNIT_AURA","player"); icons()
''')

lua = session('OwlUnitFramesDB={gearCooldowns={["item:13:50348"]={expires=1800000030}}}')
lua.execute(r'''
icons(30); assert(gear.icons[1].timeText.text=="30")
advance_time(5); run_slash("config on"); run_slash("config off")
icons(30); assert(gear.icons[1].timeText.text=="25")
''')

lua = session()
lua.execute(r'''
-- Real report: Strike of the Seas (38257), Spell Power aura (47816).
-- A name-only GetItemSpell must not require a separate hand-written item entry.
equipped={[13]={id=38257,useName="Сила заклинаний",start=GetTime(),duration=120}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13)
auras={aura(47816,20,"player")}; auras[1].name="Сила заклинаний"
dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].spellID==47816 and gear.icons[1].timeText.text=="20")
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==240 and x+40==280)
advance_time(5); icons(40); assert(gear.icons[1].timeText.text=="15")
auras={}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].timeText.text=="115")
-- Late metadata becomes available while the item is used, without an equipment swap.
equipped={[13]={id=900555,uncached=true}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13)
equipped[13].uncached=nil; equipped[13].spell=900556
equipped[13].start=GetTime(); equipped[13].duration=120
auras={aura(900556,12,"player")}; dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].spellID==900556)
''')

lua=session()
lua.execute(r'''
equipped={[13]={id=900001,useName="Shared effect",start=GetTime(),duration=120},
    [14]={id=900002,useName="Shared effect",start=GetTime(),duration=120}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13)
auras={aura(900003,20,"player")}; auras[1].name="Shared effect"
dispatch("UNIT_AURA","player"); icons(30,30) -- Ambiguous names cannot pick a source.
equipped[14]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",14); icons(40)
auras[1].caster="party1"; dispatch("UNIT_AURA","player"); icons(30)
auras[1].caster=nil; dispatch("UNIT_AURA","player"); icons(30)
auras[1].caster="player"; auras[1].name="Unrelated class proc"
dispatch("UNIT_AURA","player"); icons(30)
advance_time(5); auras={aura(900003,20,"player")}; auras[1].name="Shared effect"
dispatch("UNIT_AURA","player"); icons(30) -- A later same-name buff is not this item's use.
''')

lua=session()
lua.execute(r'''
equipped={[13]={id=900111,spell=900112,start=GetTime(),duration=180},
    [14]={id=50360,start=GetTime(),duration=80},
    [10]={id=888,start=GetTime(),duration=60},[11]={id=50398,start=GetTime(),duration=20}}
auras={aura(900112,12,"player")}; dispatch("PLAYER_EQUIPMENT_CHANGED",13)
icons(40,30,30,30)
local slots={13,11,10,14}; local positions={240,68,34,0}
for i,slot in ipairs(slots) do
    assert(gear.icons[i].slot==slot,"active effects first, then cooldowns shortest to longest")
    local _,_,_,x,y=gear.icons[i]:GetPoint(); assert(x==positions[i] and y==0)
end
advance_time(15); auras={}; dispatch("UNIT_AURA","player"); icons(30,30,30,30)
for i,slot in ipairs({11,10,14,13}) do assert(gear.icons[i].slot==slot) end
''')

lua=session('OwlUnitFramesDB={gearCooldowns={["item:13:50348"]={expires=1799999990}}}')
lua.execute(r'''
icons(30); assert(gear.icons[1].ready,"known expired ICD must survive reload as ready")
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==0,"one ready icon must stay at the left HP edge")
auras={aura(71644,20,"player")}; proc(71644); dispatch("UNIT_AURA","player"); icons(40)
assert(not gear.icons[1].ready and gear.icons[1].glow[1]:IsShown())
advance_time(46); auras={}; dispatch("UNIT_AURA","player"); icons(30)
assert(gear.icons[1].ready)
equipped={}; dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons()
''')

lua=session()
lua.execute(r'''
equipped={[13]={id=900111,spell=900112,start=GetTime(),duration=30},
    [10]={id=888,start=GetTime(),duration=90}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(30,30)
advance_time(31); icons(30,30)
assert(gear.icons[1].slot==13 and gear.icons[1].ready and gear.icons[2].timeText.text=="59")
advance_time(60); icons(30,30)
assert(gear.icons[1].ready and gear.icons[2].ready)
''')

lua=session()
lua.execute(r'''
equipped={[13]={id=900111,spell=900112,start=GetTime(),duration=30}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(30)
advance_time(5)
function GetInventoryItemCooldown() return nil,nil,0 end
advance_time(1); icons(30)
assert(not gear.icons[1].ready and gear.icons[1].timeText.text=="24", "missing API snapshot cannot mark an unfinished native CD ready")
function GetInventoryItemCooldown() return 0,0,1 end
advance_time(1); icons(30)
assert(not gear.icons[1].ready and gear.icons[1].timeText.text=="23", "zero API sentinel cannot cancel the confirmed native deadline")
dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(30)
assert(not gear.icons[1].ready and gear.icons[1].timeText.text=="23", "metadata rebuild must preserve the same equipped source's native deadline")
advance_time(25); icons(30); assert(gear.icons[1].ready)
''')

lua=session()
lua.execute(r'''
-- CD and readiness share the left grid; the active buff temporarily moves to the right.
equipped={[13]={id=38257,start=GetTime(),duration=120}}
auras={aura(47816,20,"player")}; dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(40)
local key=gear.icons[1].sourceKey
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==240)
advance_time(21); auras={}; dispatch("UNIT_AURA","player"); icons(30)
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==0 and gear.icons[1].sourceKey==key)
advance_time(100); icons(30)
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==0 and gear.icons[1].ready)
equipped[13].start=GetTime(); auras={aura(47816,20,"player")}
dispatch("UNIT_AURA","player"); icons(40)
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==240 and gear.icons[1].sourceKey==key)
''')

lua=session()
lua.execute(r'''
-- Readiness must not reorder already restored sources when a second CD reaches zero.
equipped={[13]={id=900111,start=GetTime(),duration=90},[10]={id=888,start=GetTime(),duration=30}}
dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(30,30)
assert(gear.icons[1].slot==10 and gear.icons[2].slot==13)
advance_time(31); icons(30,30)
local _,_,_,x=gear.icons[1]:GetPoint(); assert(x==34 and gear.icons[1].ready)
advance_time(60); icons(30,30)
local _,_,_,x=gear.icons[1]:GetPoint()
assert(gear.icons[1].slot==10 and x==34 and gear.icons[2].slot==13,
    "ready transition must preserve the same logical cells rather than sorting equal zeros by slot")
''')

lua=session()
lua.execute(r'''
equipped={}; auras={}
for _,slot in ipairs({13,14,1,2,3}) do
    equipped[slot]={id=910000+slot,spell=920000+slot,start=GetTime(),duration=120}
    auras[#auras+1]=aura(920000+slot,20,"player")
end
for slot=4,11 do equipped[slot]={id=910000+slot,start=GetTime(),duration=90} end
dispatch("PLAYER_EQUIPMENT_CHANGED",13)
icons(40,40,40,40,40,30,30,30,30,30,30,30,30)
local seen={}
for i,icon in ipairs(gear.icons) do
    if icon:IsShown() then
        assert(not seen[icon.sourceKey],"one source cannot occupy both state grids")
        seen[icon.sourceKey]=true
        local _,_,_,x,y=icon:GetPoint()
        if i<=5 then assert(x>=148 and x+40<=280 and y==(i<=3 and 0 or 44))
        else assert(x>=0 and x+30<=132 and y==(i<=9 and 0 or 34)) end
    end
end
assert(gear:GetHeight()==84,"the grids must wrap independently and retain the middle gap")
''')

lua = session()
lua.execute(r'''
local options = assert(OwlUIEquipmentOptions, "equipment settings category")
assert(options.parent=="Owl UI" and options.name=="Настройка тринек/чарок/вещей")
assert(not options.kindButton and not options.pickButton and not OwlUIEquipmentPicker)
assert(options.itemInput:GetName() and options.auraInput:GetName() and options.itemInput:GetName()~=options.auraInput:GetName(),
    "native InputBoxTemplate regions require independent names")
itemCache = {[9001]={name="Custom trinket",loc="INVTYPE_TRINKET"},
    [9002]={name="Twin",loc="INVTYPE_FINGER"},[9003]={name="Twin",loc="INVTYPE_FINGER"},
    [9004]={name="Food",loc=""},[888]={name="Gloves",loc="INVTYPE_HAND"},[999]={name="Cloak",loc="INVTYPE_CLOAK"},
    [50348]={name="Built-in",loc="INVTYPE_TRINKET"}}
function itemLink(id,enchant) return "item:"..id..":"..(enchant or 0)..":0:0:0:0" end
function GetItemInfo(input)
    local id = tonumber(input) or tonumber(tostring(input):match("item:(%d+)"))
    if not id then for candidate,data in pairs(itemCache) do if data.name==input then id=candidate; break end end end
    local data = itemCache[id]
    if data then return data.name,itemLink(id),4,80,80,"Armor","",1,data.loc,"item-icon" end
end
bagItems = {itemLink(9002),itemLink(9003),itemLink(888,3604)}
function GetContainerNumSlots(bag) return bag==0 and #bagItems or 0 end
function GetContainerItemLink(bag,slot) return bag==0 and bagItems[slot] end
function addItem(item,aura)
    options.itemInput:SetText(item); options.auraInput:SetText(aura or "")
    options.addButton:OnClick()
end
function customCount() local n=0; for _ in pairs(OwlUnitFramesDB.customEquipment) do n=n+1 end; return n end
function shownIcons() local count=0; for _,icon in ipairs(gear.icons) do if icon:IsShown() then count=count+1 end end; return count end
equipped={}; dispatch("PLAYER_EQUIPMENT_CHANGED",13)
options:Show()
addItem("9001")
assert(customCount()==0 and options.status:GetText():find("Укажи ID или точное имя бафа",1,true),"unknown links need a manual effect")
addItem("9001","99001")
assert(customCount()==1 and OwlUnitFramesDB.customEquipment["item:9001"].auraID==99001)
local originalBags=bagItems
bagItems={itemLink(9001,3789),itemLink(9001,2673)}
addItem("9001","99002")
assert(OwlUnitFramesDB.customEquipment["item:9001"].auraID==99002,
    "manual item effects must not depend on different enchants on other copies")
bagItems=originalBags; addItem("9001","99001")
assert(shownIcons()==0,"bag-only items must not appear equipped")
equipped[13]={id=9001}; dispatch("PLAYER_EQUIPMENT_CHANGED",13)
assert(shownIcons()==1 and gear.icons[1]:GetWidth()==30 and gear.icons[1].timeText.text=="45"
    and not gear.icons[1].ready,"a newly equipped custom passive item uses the 45s estimate")
auras={aura(99001,12,"player")}; dispatch("UNIT_AURA","player"); icons(40)
assert(OwlUnitFramesDB.gearCooldowns["item:13:9001"].cause=="equip","aura discovery alone must not restart the equip timer")
auras={}; dispatch("UNIT_AURA","player"); icons(30)
-- Duplicate names are rejected and consumables are not accepted as equipment.
addItem("Twin","99002"); assert(customCount()==1)
addItem("9004","99002"); assert(customCount()==1)
-- Exact names resolve; explicit aura names are compared to live aura names.
addItem("Custom trinket","My proc"); assert(customCount()==1)
auras={aura(99009,8,"player")}; auras[1].name="My proc"; dispatch("UNIT_AURA","player"); icons(40)
auras={}; dispatch("UNIT_AURA","player")
-- Uncached IDs show a bounded loading state, then resume the original explicit add.
addItem("99999","99002"); assert(customCount()==1)
assert(options.loading:IsShown() and not options.addButton:IsEnabled())
options.addButton:OnClick(); assert(customCount()==1,"a repeated add during loading must be ignored")
local _,_,_,before=options.loading.segment:GetPoint()
advance_time(.3)
local _,_,_,after=options.loading.segment:GetPoint()
assert(before~=after,"loading indicator must animate without an invented percentage")
itemCache[99999]={name="Loaded trinket",loc="INVTYPE_TRINKET"}
advance_time(.3)
assert(customCount()==2 and OwlUnitFramesDB.customEquipment["item:99999"].auraID==99002)
assert(not options.loading:IsShown() and options.addButton:IsEnabled())
options.rows[2].deleteButton:OnClick(); assert(customCount()==1)
addItem("99998","99003"); advance_time(9)
assert(customCount()==1 and not options.loading:IsShown() and options.addButton:IsEnabled()
    and options.status:GetText():find("Повтори",1,true),"loading needs an actionable timeout")
addItem("99997","99003"); options.itemInput:SetText("9001")
assert(not options.loading:IsShown() and options.addButton:IsEnabled(),"editing cancels the previous request")
itemCache[99997]={name="Stale trinket",loc="INVTYPE_TRINKET"}; advance_time(.3)
assert(customCount()==1,"stale requests must never save a changed form")
addItem("99996","99003"); options:Hide()
assert(not options.loading:IsShown() and options.addButton:IsEnabled(),"closing cancels loading")
options:Show()
addItem("99994")
itemCache[99994]={name="Unknown effect",loc="INVTYPE_TRINKET"}; advance_time(.3)
assert(customCount()==1 and not options.loading:IsShown() and options.addButton:IsEnabled()
    and options.status:GetText():find("Укажи ID или точное имя бафа",1,true),"loaded metadata must still pass effect validation")
addItem(itemLink(999,3722))
assert(customCount()==2 and OwlUnitFramesDB.customEquipment["enchant:3722"],"known enchants need no manual source toggle")
options.rows[1].deleteButton:OnClick(); assert(customCount()==1)
-- Delete immediately removes custom tracking and restores built-in behavior.
options:Show(); options.rows[1].deleteButton:OnClick(); assert(customCount()==0 and shownIcons()==0)
equipped[13]={id=50348}; dispatch("PLAYER_EQUIPMENT_CHANGED",13)
addItem("50348","99005")
auras={aura(71644,10,"player")}; dispatch("UNIT_AURA","player"); icons(30)
auras={aura(99005,10,"player")}; dispatch("UNIT_AURA","player"); icons(40)
options.rows[1].deleteButton:OnClick()
auras={aura(71644,10,"player")}; dispatch("UNIT_AURA","player"); icons(40)
-- Enchants are selected by enchanted gear links and use a separate key.
equipped={ [10]={id=888,enchant=3604,spell=54758} }; auras={}; dispatch("PLAYER_EQUIPMENT_CHANGED",10)
addItem(itemLink(888,3604),"54758")
assert(OwlUnitFramesDB.customEquipment["enchant:3604"] and customCount()==1)
assert(OwlUnitFramesDB.customEquipment["enchant:3604"].link==itemLink(888,3604),"keep the selected enchant in saved links")
local originalSpellInfo=GetSpellInfo
function GetSpellInfo(id) if id==54758 then return "Acceleration","","buff-icon" end; return originalSpellInfo(id) end
addItem(itemLink(888,3604),"Acceleration")
assert(customCount()==1 and not OwlUnitFramesDB.customEquipment["item:888"]
    and OwlUnitFramesDB.customEquipment["enchant:3604"].auraName=="Acceleration","engineering effect names and IDs must select the same source")
GetSpellInfo=originalSpellInfo; addItem(itemLink(888,3604),"54758")
auras={aura(54758,9,"player")}; dispatch("UNIT_AURA","player"); icons(40)
auras={}; dispatch("UNIT_AURA","player"); icons(30)
options.itemInput:SetFocus()
function IsModifiedClick() return true end
HandleModifiedItemClick(itemLink(9001))
assert(options.itemInput:GetText()==itemLink(9001) and not bagsOpened)
function GetCursorInfo() return "item",9002,itemLink(9002) end
function ClearCursor() cursorCleared=true end
options.itemInput:OnReceiveDrag(); assert(cursorCleared and options.itemInput:GetText()==itemLink(9002))
-- Chat links keep their native destination, outside the picker no selection is made.
options.itemInput:SetFocus()
function ChatEdit_GetActiveWindow() return {} end
HandleModifiedItemClick(itemLink(9001)); assert(options.itemInput:GetText()==itemLink(9002))
function ChatEdit_GetActiveWindow() end
options.itemInput:ClearFocus()
HandleModifiedItemClick(itemLink(9001)); assert(options.itemInput:GetText()==itemLink(9002))
-- Editing updates one record; changing its source removes the old custom record.
bagItems={}; equipped={}; dispatch("PLAYER_EQUIPMENT_CHANGED",10)
options.rows[1].editButton:OnClick(); options.auraInput:SetText("99007"); options.addButton:OnClick()
assert(customCount()==1 and OwlUnitFramesDB.customEquipment["enchant:3604"].auraID==99007)
addItem("99995","99003"); combat=true; dispatch("PLAYER_REGEN_DISABLED")
assert(not options.loading:IsShown() and options.addButton:IsEnabled(),"combat must cancel a pending add")
''')

lua = session(r'''
OwlUnitFramesDB={customEquipment={
    ["item:9001"]={kind="item",itemID=9001,name="Saved",auraID=99001},
    invalid={kind="item",itemID="invalid"},broken="bad"}}
equipped={[13]={id=9001},[14]={id=9001}}
''')
lua.execute(r'''
assert(OwlUnitFramesDB.customEquipment["item:9001"].auraID==99001
    and not OwlUnitFramesDB.customEquipment.invalid and not OwlUnitFramesDB.customEquipment.broken)
icons(30)
auras={aura(99001,10,"player")}; dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].sourceKey=="ambiguous:99001","same aura on two items must not produce duplicates")
proc(99001); assert(not next(OwlUnitFramesDB.gearCooldowns),"ambiguous custom effects cannot invent an ICD")
equipped[13].start=GetTime(); equipped[13].duration=30; equipped[13].spell=99001
equipped[14].start=GetTime(); equipped[14].duration=45; equipped[14].spell=99001
dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons(40)
advance_time(11); auras={}; dispatch("UNIT_AURA","player"); icons(30,30)
assert(gear.icons[1].timeText.text=="19" and gear.icons[2].timeText.text=="34",
    "ambiguous buffs must not hide individually measured item cooldowns after ending")
auras={aura(99001,10,"player")}
equipped[14]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",14); icons(40)
equipped[13]=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",13); icons()
assert(OwlUnitFramesDB.customEquipment["item:9001"],"unequipping must not delete user settings")
''')

lua = session(r'''
OwlUnitFramesDB={customEquipment={ ["item:9001"]={kind="item",itemID=9001,name="Custom",auraName="Shared effect"} }}
equipped={[13]={id=9001},[14]={id=50348}}
local originalGetSpellInfo=GetSpellInfo
function GetSpellInfo(id) if id==71644 then return "Shared effect","","buff-icon" end; return originalGetSpellInfo(id) end
''')
lua.execute(r'''
auras={aura(71644,10,"player")}; auras[1].name="Shared effect"
dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].sourceKey=="ambiguous:71644","ID/name collisions must be a shared effect, not an arbitrary item")
proc(71644); assert(not next(OwlUnitFramesDB.gearCooldowns),"ambiguous names cannot justify a built-in per-item ICD")
''')

lua = session(r'''
OwlUnitFramesDB={customEquipment={ ["item:9001"]={kind="item",itemID=9001,name="Custom",auraName="Shared effect"} }}
equipped={[13]={id=9001},[14]={id=50348}}
local originalGetSpellInfo=GetSpellInfo
function GetSpellInfo(id) if id==71644 then return end; return originalGetSpellInfo(id) end
''')
lua.execute(r'''
auras={aura(71644,10,"player")}; auras[1].name="Shared effect"
dispatch("UNIT_AURA","player"); icons(40)
assert(gear.icons[1].sourceKey=="ambiguous:71644","live aura names must resolve collisions even before spell metadata is cached")
proc(71644); assert(not next(OwlUnitFramesDB.gearCooldowns))
auras={}; gear.observedNames=nil; dispatch("PLAYER_EQUIPMENT_CHANGED",13)
dispatch("COMBAT_LOG_EVENT_UNFILTERED",GetTime(),"SPELL_AURA_APPLIED",
    "PLAYER","me",0,"PLAYER","me",0,71644,"Shared effect",1,"BUFF")
assert(not next(OwlUnitFramesDB.gearCooldowns),"CLEU arriving before UNIT_AURA must also reject ambiguous ICD attribution")
''')

print("PASS: Lua 5.1; gear grids, custom settings, validation, bounded loading, cancellation, links and effect overrides.")
