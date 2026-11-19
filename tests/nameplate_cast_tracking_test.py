"""Continue identified enemy casts without target/hover; consume 3.3.5 combat log."""
import runpy
from pathlib import Path

lua = runpy.run_path(str(Path(__file__).with_name("nameplate_ui_test.py")))["lua"]
lua.execute(r"""
for _, plate in ipairs(children) do plate.visible=false; if plate.OnHide then plate:OnHide() end end
fontFailures = nil
clockTime = 100
targetName, targetAttackable, unitGUIDs.target = "Tracked caster", true, "TRACK-A"
mouseoverName, mouseoverAttackable, unitGUIDs.mouseover = nil, false, nil
local plate = makePlate({1,0,0}, true, false, "Tracked caster")
children = {plate}
unitCasts.target = {name="Fireball", icon="Interface\\Icons\\Fireball", startMS=100000, endMS=104000}
driver:OnUpdate(0.2)
local bar = plate.health.bars[1].castBar
assert(bar and bar:IsShown() and bar.nameText.text=="Fireball")
local function clearTarget()
    targetName,targetAttackable,unitGUIDs.target,unitCasts.target,unitChannels.target=nil,false,nil,nil,nil
    driver:OnEvent("PLAYER_TARGET_CHANGED")
end
clearTarget()
plate.cast:Hide()
clockTime=101
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Fireball" and bar.timeText.text=="3,0с",
    "a cast already read by GUID disappears when target and native castbar disappear")
assert(math.abs(bar.value-0.25)<0.000001 and bar.iconFrame:IsShown())
clockTime=104
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "cached cast must expire")

-- 12340 GetSpellInfo cast time is return SEVEN, not modern return four.
spellInfo = {
    [133] = {"Fireball", "", "Interface\\Icons\\Fireball", 12345, false, 0, 2500},
    [999] = {"Unknown", "", "Interface\\Icons\\Unknown", 12345, false, 0, 0},
    [116] = {"Frostbolt", "", "Interface\\Icons\\Frostbolt", 12345, false, 0, 3000},
}
local function log(event, source, dest, id, name, extraID, extraName)
    driver:OnEvent("COMBAT_LOG_EVENT_UNFILTERED", clockTime, event, source, "Same name", 0,
        dest, "Same name", 0, id, name, 4, extraID, extraName, 4)
end
clockTime=105
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Fireball" and bar.timeText.text=="~2,5с",
    "new combat-log cast on an identified plate needs an explicitly approximate timer")
clockTime=106
driver:OnUpdate(0.001)
assert(bar.timeText.text=="~1,5с" and math.abs(bar.value-0.4)<0.000001)
log("SPELL_CAST_FAILED", "TRACK-A", nil, 999, "Unknown")
driver:OnUpdate(0.001)
assert(bar:IsShown(), "late failure of a different spell must not stop current cast")
log("SPELL_INTERRUPT", "TRACK-A", "OTHER", 1766, "Kick", 133, "Fireball")
driver:OnUpdate(0.001)
assert(bar:IsShown(), "interrupt must use destination GUID, not source")
plate.cast.visible=true
plate.cast.minimum,plate.cast.maximum,plate.cast.value=0,100,40
plate.castIcon:SetTexture("Interface\\Icons\\Fireball"); plate.castIcon:Show()
log("SPELL_INTERRUPT", "OTHER", "TRACK-A", 1766, "Kick", 133, "Fireball")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "stale shown native frame resurrected an interrupted enemy cast")
plate.cast:Hide()

log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
log("SPELL_CAST_SUCCESS", "TRACK-A", nil, 133, "Fireball")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "success must stop regular cast")
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
log("SPELL_CAST_FAILED", "TRACK-A", nil, 133, "Fireball")
driver:OnUpdate(0.001)
assert(not bar:IsShown())
log("SPELL_CAST_START", "TRACK-A", nil, 999, "Unknown")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "unknown duration must not create a fabricated countdown")

-- Same-name creatures cannot borrow a GUID, even with a usable spell duration.
local unbound = makePlate({1,0,0},true,false,"Tracked caster")
children={plate,unbound}
driver:OnUpdate(0.2)
log("SPELL_CAST_START", "UNKNOWN-GUID", nil, 133, "Fireball")
driver:OnUpdate(0.001)
local unboundHP=unbound.health.bars[1]
assert(not unboundHP.castBar or not unboundHP.castBar:IsShown(), "combat log guessed identity from name")
assert(not bar:IsShown())

-- A current exact unit snapshot supersedes estimated time, then nil cancels it.
clockTime=106.01
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
targetName,targetAttackable,unitGUIDs.target="Tracked caster",true,"TRACK-A"
unbound.alpha=0.6
unitCasts.target={name="Fireball",icon="Interface\\Icons\\Fireball",startMS=106010,endMS=110010}
driver:OnUpdate(0.001)
assert(bar.timeText.text=="4,0с", "exact unit time did not replace estimate")
log("SPELL_INTERRUPT", "OTHER", "TRACK-A", 1766, "Kick", 133, "Fireball")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "stale exact snapshot resurrected a CLEU-interrupted cast")
clockTime=106.05
log("SPELL_CAST_START", "TRACK-A", nil, 116, "Frostbolt")
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Frostbolt", "new START forgot the stopped old unit snapshot")
clearTarget()
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Frostbolt", "old unit snapshot overwrote the newer GUID cast")
-- A genuinely new snapshot of the same spell is allowed.
targetName,targetAttackable,unitGUIDs.target="Tracked caster",true,"TRACK-A"
unitCasts.target={name="Fireball",icon="Interface\\Icons\\Fireball",startMS=106100,endMS=110100}
clockTime=106.1
driver:OnUpdate(0.001)
assert(bar:IsShown(), "stop record suppressed a new cast of the same spell")
plate.cast.visible=true
plate.cast.minimum,plate.cast.maximum,plate.cast.value=0,100,40
unitCasts.target=nil
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "authoritative empty unit API must clear cached cast")
clearTarget()
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "stale native frame resurrected unit-API cancellation after losing target")
plate.cast:Hide()

-- A newer START must survive a native icon left over from the old cast.
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
plate.cast:Show()
log("SPELL_CAST_START", "TRACK-A", nil, 116, "Frostbolt")
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Frostbolt", "old native metadata replaced newer combat-log cast")
plate.cast:Hide()
clockTime=107.1
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text=="Frostbolt" and bar.timeText.text=="~2,0с")

-- Expired estimates may still have a native bar (e.g. cast delay). Stop events
-- must still identify that spell instead of reviving the old native graphics.
plate.cast:Show()
plate.castIcon:SetTexture("Interface\\Icons\\Frostbolt")
clockTime=110
driver:OnUpdate(0.2)
assert(bar:IsShown(), "native fallback should remain available after estimate expires")
log("SPELL_INTERRUPT", "OTHER", "TRACK-A", 1766, "Kick", 116, "Frostbolt")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "interrupt was lost after estimated timer expiry")
plate.cast:Hide()

targetName,targetAttackable,unitGUIDs.target="Tracked caster",true,"TRACK-A"
unitChannels.target={name="Drain",icon="Interface\\Icons\\Drain",startMS=110000,endMS=115000}
driver:OnUpdate(0.001)
log("SPELL_CAST_SUCCESS", "TRACK-A", nil, 1120, "Drain")
driver:OnUpdate(0.001)
assert(bar:IsShown(), "channel SUCCESS is a start, not an end")
clearTarget()
clockTime=111
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.timeText.text=="4,0с" and math.abs(bar.value-0.8)<0.000001,
    "observed channel must continue shrinking without a unit")
log("UNIT_DIED", "OTHER", "TRACK-A")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "death must clear a cached channel")
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
driver:OnUpdate(0.001)
assert(bar:IsShown())
plate.visible=false; plate:OnHide()
plate.visible=true; plate:OnShow()
driver:OnUpdate(0.2)
assert(not bar:IsShown(), "recycled plate must not inherit former creature's cast")

targetName,targetAttackable,unitGUIDs.target="Tracked caster",true,"TRACK-A"
driver:OnUpdate(0.001); driver:OnUpdate(0.001)
clearTarget()
log("SPELL_CAST_START", "TRACK-A", nil, 133, "Fireball")
driver:OnUpdate(0.001)
assert(bar:IsShown())
driver:OnEvent("PLAYER_ENTERING_WORLD")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "zone change retained previous world's cast")
""")
print("PASS: Lua 5.1; cast continuation, 12340 combat log, approximate timing, cancellation/interrupt/death, GUID isolation and recycling.")
