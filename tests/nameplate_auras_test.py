"""Own-aura behavior on the real addon, using the shared WoW API test doubles."""
import runpy
from pathlib import Path

scope = runpy.run_path(str(Path(__file__).with_name("nameplate_ui_test.py")))
lua = scope["lua"]
lua.execute(r"""
for _, plate in ipairs(children) do
    plate.visible = false
    if plate.OnHide then plate:OnHide() end
end
fontFailures = nil
targetName, targetAttackable = "Same enemy", true
mouseoverName, mouseoverAttackable = nil, false
clockTime = 100
local first = makePlate({1, 0, 0}, true, false, "Same enemy")
local second = makePlate({1, 1, 0}, true, false, "Same enemy")
second.alpha = 0.6
children = {first, second}
unitGUIDs.target = "MOB-A"
targetHealth, targetMaxHealth = 2300, 10000
first.health.hp, first.health.maximum = 2300, 10000
second.health.hp, second.health.maximum = 7500, 10000
local function aura(name, id, caster, duration, expires)
    return {name, "", "Interface\\Icons\\" .. name, 1, "Magic", duration, expires, caster, false, false, id}
end
unitDebuffs.target = {
    aura("Moonfire", 48463, "player", 12, 111),
    aura("Moonfire", 48463, "party1", 12, 109),
    aura("InsectSwarm", 48468, "player", 12, 103),
    aura("PetDebuff", 777, "pet", 10, 110),
    aura("VehicleDebuff", 778, "vehicle", 10, 110),
}
local firstEffects = unitDebuffs.target
local function visible(bar)
    local result = {}
    for _, icon in ipairs(bar.debuffIcons or {}) do if icon:IsShown() then result[#result + 1] = icon end end
    return result
end
driver:OnUpdate(0.2)
driver:OnUpdate(0.001)
local firstBar, secondBar = first.health.bars[1], second.health.bars[1]
local function arrows(bar)
    local left, right = findArrow(bar, "left"), findArrow(bar, "right")
    assert((left and left.visible) == (right and right.visible))
    return left and left.visible
end
assert(arrows(firstBar) and not arrows(secondBar) and firstBar.healthText.text == "2.3k")
local icons = visible(firstBar)
assert(#icons == 2, "show only the player's debuffs, excluding the same spell from another druid, pet and vehicle")
assert(icons[1].image:GetTexture() == "Interface\\Icons\\Moonfire" and icons[2].image:GetTexture() == "Interface\\Icons\\InsectSwarm")
assert(icons[1].timer.text == "11" and icons[2].timer.text == "3", "exact expiration times must drive timers")
assert(icons[1].timer.anchor[1] == "CENTER" and icons[1].timer.anchor[2] == icons[1], "timer must be on the spell icon")
assert(icons[1].points.BOTTOMLEFT[1] == firstBar and icons[1].points.BOTTOMLEFT[3] == 0, "left-align icons to the unchanged HP")
assert(icons[2].points.BOTTOMLEFT[3] == 23 and icons[1].width == 20 and icons[1].height == 20)
assert(#visible(secondBar) == 0, "an unidentified same-name mob must not inherit another mob's debuffs")
assert(firstBar.height == 8 and math.abs(firstBar.width - 89.1) < 0.000001 and firstBar.anchor[5] == 10, "auras changed agreed HP geometry")

clockTime = 101.2
driver:OnUpdate(0.001)
assert(icons[1].timer.text == "10" and icons[2].timer.text == "2", "timers must update between HP refreshes")
assert(driver.events.COMBAT_LOG_EVENT_UNFILTERED and driver.events.UNIT_AURA)
unitDebuffs.target[1], unitDebuffs.target[3] = unitDebuffs.target[3], unitDebuffs.target[1]
driver:OnEvent("UNIT_AURA", "target")
driver:OnUpdate(0.001)
assert(visible(firstBar)[1].image:GetTexture() == "Interface\\Icons\\Moonfire", "UnitDebuff slot changes must not reorder previously known own effects")
local function combat(event, source, destination, spell, auraType)
    driver:OnEvent("COMBAT_LOG_EVENT_UNFILTERED", clockTime, event, source, "source", 0, destination, "Same enemy", 0, spell, "spell", 1, auraType or "DEBUFF")
end
combat("SPELL_AURA_REFRESH", "OTHER-PLAYER", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(icons[1].timer.text == "10", "another druid refreshed our timer")
combat("SPELL_AURA_REMOVED", "OTHER-PLAYER", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 2, "another druid removed our icon")

unitGUIDs.target = "MOB-B"
targetHealth = 8600
unitDebuffs.target = {aura("Moonfire", 48463, "player", 12, 107.2)}
local secondEffects = unitDebuffs.target
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 2 and visible(firstBar)[2].image:GetTexture() == "Interface\\Icons\\InsectSwarm", "target GUID arriving before native alpha must not overwrite a continuously visible mob's confirmed identity")
assert(firstBar.healthText.text == "2.3k" and secondBar.healthText.text == "7.5k",
    "stale target alpha must keep native HP on both same-name plates")
assert(not arrows(firstBar) and not arrows(secondBar), "stale target alpha must clear both target markers")
first.alpha, second.alpha = 0.6, 1
driver:OnUpdate(0.001)
assert(not arrows(secondBar) and secondBar.healthText.text == "7.5k", "pending identity must keep native HP")
driver:OnUpdate(0.001)
assert(not arrows(firstBar) and arrows(secondBar) and firstBar.healthText.text == "2.3k"
    and secondBar.healthText.text == "8.6k", "settled target should supply HP and arrows only on B")
assert(#visible(firstBar) == 2 and #visible(secondBar) == 1, "switching targets must keep GUID-bound effects on both visible mobs")
assert(visible(firstBar)[1].timer.text == "10" and visible(secondBar)[1].timer.text == "6", "same-name mobs need independent timers")

-- The inverse contradiction: two inferred plates claim the same unit GUID.
first.alpha, second.alpha = 1, 0.6
unitGUIDs.target, unitGUIDs.mouseover = "MOB-A", "MOB-A"
targetHealth, mouseoverHealth, mouseoverMaxHealth = 2450, 2450, 10000
mouseoverName, mouseoverAttackable = "Same enemy", true
second.highlight:Show()
unitDebuffs.target, unitDebuffs.mouseover = firstEffects, firstEffects
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0 and #visible(secondBar) == 0, "one GUID inferred on different plates must not transfer icons to the mouseover candidate")
assert(not arrows(firstBar) and not arrows(secondBar) and firstBar.healthText.text == "2.3k"
    and secondBar.healthText.text == "7.5k", "conflicting mouseover must fall back to native HP on both plates")
unitGUIDs.mouseover = nil
mouseoverName, mouseoverAttackable = nil, false
second.highlight:Hide()
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 2 and #visible(secondBar) == 1, "a transient conflict must preserve the other continuously visible mob without rehovering it")
assert(arrows(firstBar) and firstBar.healthText.text == "2.5k")
unitGUIDs.mouseover = "MOB-B"
mouseoverHealth = 8600
unitDebuffs.mouseover = secondEffects
mouseoverName, mouseoverAttackable = "Same enemy", true
second.highlight:Show()
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 2 and #visible(secondBar) == 1, "separate GUIDs should recover once both observations agree")
assert(secondBar.healthText.text == "8.6k", "confirmed mouseover must restore live HP")
targetName, targetAttackable = nil, false
unitGUIDs.mouseover, mouseoverHealth = "MOB-A", 2450
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.001)
assert(secondBar.healthText.text == "7.5k", "stale highlight must not give A's mouseover HP to B")
targetName, targetAttackable = "Same enemy", true
first.alpha, second.alpha = 0.6, 1
unitGUIDs.target, unitGUIDs.mouseover = "MOB-B", nil
unitDebuffs.target, unitDebuffs.mouseover = secondEffects, nil
mouseoverName, mouseoverAttackable = nil, false
second.highlight:Hide()

clockTime = 103.5
combat("SPELL_AURA_REFRESH", "PLAYER-GUID", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 1 and visible(firstBar)[1].timer.text == "12", "own off-target refresh must update a learned duration; expired icons must disappear")
combat("SPELL_AURA_REMOVED", "PLAYER-GUID", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0 and #visible(secondBar) == 1, "removal must affect only the destination GUID")
combat("SPELL_AURA_APPLIED", "PLAYER-GUID", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 1 and visible(firstBar)[1].timer.text == "", "a fresh off-target application must show its confirmed icon without inventing duration")
combat("SPELL_AURA_REMOVED", "PLAYER-GUID", "MOB-A", 48463)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0)

first.highlight:Show()
unitGUIDs.mouseover = "MOB-A"
mouseoverName, mouseoverAttackable = "Same enemy", true
unitDebuffs.mouseover = {aura("InsectSwarm", 48468, "player", 12, 111.5)}
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 1 and visible(firstBar)[1].timer.text == "8", "mouseover should acquire the correct GUID without changing target")

-- Contradictory target/mouseover matching must hide rather than guess.
first.alpha, second.alpha = 1, 0.6
unitGUIDs.target = "MOB-A"
unitGUIDs.mouseover = "MOB-B"
unitDebuffs.target = {aura("Moonfire", 48463, "player", 12, 112)}
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0, "conflicting GUIDs mapped to one plate must not mix effects")
unitGUIDs.mouseover = nil
mouseoverName, mouseoverAttackable = nil, false
first.highlight:Hide()
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 1 and visible(firstBar)[1].image:GetTexture() == "Interface\\Icons\\Moonfire")

first.visible = false
first:OnHide()
assert(#visible(firstBar) == 0, "OnHide must immediately hide all icons")
first.alpha, second.alpha = 1, 1
first.visible = true
first:OnShow()
unitGUIDs.target = "UNKNOWN-MOB"
driver:OnUpdate(0.016)
assert(#visible(firstBar) == 0, "recycled or reappearing plates must not inherit a prior GUID")

first.alpha, second.alpha = 1, 0.6
unitGUIDs.target = "MOB-A"
unitDebuffs.target = {aura("Moonfire", 48463, "party1", 12, 112)}
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0, "only foreign auras must leave no row, even with previously cached own effects")

unitDebuffs.target = {}
for i = 1, 8 do unitDebuffs.target[i] = aura("Debuff" .. i, 900+i, "player", 30, 125+i) end
driver:OnEvent("UNIT_AURA", "target")
driver:OnUpdate(0.001)
icons = visible(firstBar)
assert(#icons == 8, "do not silently whitelist only moonkin DoTs")
assert(icons[5].points.BOTTOMLEFT[4] == 30, "overflow should wrap above the HP row")
for _, icon in ipairs(icons) do assert(icon.points.BOTTOMLEFT[3] + icon.width <= firstBar.width, "icon row exceeds HP width") end
assert(firstBar.height == 8 and firstBar.anchor[5] == 10, "multiple aura rows shifted HP")

-- A non-expiring aura has no fake countdown.
unitDebuffs.target = {aura("Permanent", 999, "player", 0, 0)}
driver:OnEvent("UNIT_AURA", "target")
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 1 and visible(firstBar)[1].timer.text == "")

unitDebuffs.target = nil
targetName, targetAttackable, unitGUIDs.target = nil, false, nil
combat("UNIT_DIED", nil, "MOB-A", nil)
driver:OnUpdate(0.001)
assert(#visible(firstBar) == 0, "death must clear cached effects regardless of source GUID")

-- Instance/zone changes clear both the cache and existing plate bindings.
second.alpha = 1
targetName, targetAttackable, unitGUIDs.target = "Same enemy", true, "MOB-B"
first.alpha = 0.6
unitDebuffs.target = {aura("Moonfire", 48463, "player", 12, 115.5)}
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assert(#visible(secondBar) == 1)
targetName, targetAttackable, unitGUIDs.target = nil, false, nil
driver:OnEvent("PLAYER_ENTERING_WORLD")
driver:OnUpdate(0.001)
assert(#visible(secondBar) == 0, "zone changes must clear stale auras")

-- A token can change more than one frame before the native selection catches up.
-- Both plates are still visible but have no bindings after the zone reset.
unitGUIDs.target, targetName, targetAttackable = "DELAYED-B", "Same enemy", true
targetHealth, targetMaxHealth = 8600, 10000
unitDebuffs.target = {aura("Moonfire", 48463, "player", 12, 115.5)}
first.alpha, second.alpha = 1, 0.6
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
driver:OnUpdate(0.001)
first.alpha, second.alpha = 0.6, 1
driver:OnUpdate(0.001)
assert(not arrows(secondBar) and secondBar.healthText.text == "7.5k", "one changed observation must not transfer a binding")
first.alpha, second.alpha = 1, 0.6
driver:OnUpdate(0.001)
first.alpha, second.alpha = 0.6, 1
driver:OnUpdate(0.001)
assert(not arrows(secondBar) and secondBar.healthText.text == "7.5k", "separate observations must not count as consecutive")
for i = 1, 6 do driver:OnUpdate(0.1) end
assert(arrows(secondBar) and secondBar.healthText.text == "8.6k" and #visible(secondBar) == 1,
    "a stable new candidate must recover the target's HP, arrows and auras without hiding either plate")
assert(not arrows(firstBar) and firstBar.healthText.text == "2.3k" and #visible(firstBar) == 0,
    "the old inferred owner must release the GUID")
""")
print("PASS: own debuffs only; centered in-icon timers, independent GUIDs, refresh/removal/expiry/death, mouseover, conflicting identities, reuse, empty row, wrapping and unchanged HP.")
