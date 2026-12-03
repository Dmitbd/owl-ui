"""Castbar acquisition, rendering and native-art lifecycle on the real Lua addon."""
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
clockTime = 11
targetName, targetAttackable, unitGUIDs.target = "Same caster", true, "CASTER-A"
mouseoverName, mouseoverAttackable, unitGUIDs.mouseover = nil, false, nil
local first = makePlate({1, 0, 0}, true, false, "Same caster")
local second = makePlate({1, 1, 0}, true, false, "Same caster")
second.alpha = 0.6
children = {first, second}
first.cast.visible = true
first.cast.minimum, first.cast.maximum, first.cast.value = 0, 100, 40
first.castBorder:Show(); first.castShield:Show(); first.castIcon:Show()
unitCasts.target = {name="Fireball", icon="Interface\\Icons\\Fireball", startMS=10000, endMS=12500}
driver:OnUpdate(0.2)
driver:OnUpdate(0.001)
local hp = first.health.bars[1]
local bar = hp.castBar
assert(bar and bar:IsShown(), "selected variant 2 castbar is absent")
assert(bar.nameText.text == "Fireball" and bar.timeText.text == "1,5с", "spell name and exact remaining seconds must be inside")
assert(math.abs(bar.value - 0.4) < 0.000001 and bar.height == 14)
assert(bar.fill.alpha == 0 and #bar.fillArtwork == 9 and #bar.trackArtwork == 9 and #bar.borderArtwork == 9,
    "cast progress, track and border must all replace the rectangular fill")
assert(math.abs(bar.fillArtwork.width - 35.64) < 0.000001 and bar.fillArtwork.height == 14
    and bar.fillArtwork.radius == 2 and bar.borderArtwork.radius == 3
    and bar.borderArtwork.height == 16 and bar.borderArtwork.x == -1,
    "rounded castbar changed content size or failed to follow the API fraction")
assert(bar.fillArtwork[1]:GetTexture() == OwlStyle.media.unitFrameBar and bar.fillArtwork[1].coords[1] == 112/128,
    "castbar must use the existing rounded texture atlas")
assert(bar.fillArtwork[1].vertex[1] == 181/255 and bar.fillArtwork[1].vertex[2] == 110/255,
    "cast progress lost the shared cast colour")
assert(bar.iconImage:GetTexture() == "Interface\\Icons\\Fireball" and bar.iconFrame.width == 16 and bar.iconFrame.height == 16)
assert(bar.anchor[1] == "TOPLEFT" and bar.anchor[2] == hp and bar.anchor[3] == "BOTTOMLEFT" and bar.anchor[5] == -7)
assert(bar.nameText.anchor[2] == bar and bar.timeText.anchor[2] == bar)
assert(hp.height == 8 and math.abs(hp.width-89.1)<0.000001 and hp.anchor[5] == 10, "castbar moved or resized HP")
assert(first.cast.alpha == 0 and first.castBorder.alpha == 0 and first.castShield.alpha == 0 and first.castIcon.alpha == 0, "native cast art remains in its old position")
for _, art in ipairs({first.castBorder, first.castShield, first.castIcon}) do
    art:SetAlpha(1); art:SetTexCoord(0,1,0,1); art:Show()
    assert(art.alpha == 0 and art.coords[2] == 0, "native cast art can flash between frames")
end
first.cast:SetAlpha(1)
assert(first.cast.alpha == 0, "native cast frame alpha can be restored while the replacement is active")

clockTime = 11.5
driver:OnUpdate(0.001)
assert(bar.timeText.text == "1,0с" and math.abs(bar.value-0.6)<0.000001, "time must advance independently of HP refresh")
assert(math.abs(bar.fillArtwork.width - 53.46) < 0.000001, "rounded progress did not advance with the timer")
unitCasts.target.endMS = 13500
driver:OnUpdate(0.001)
assert(bar.timeText.text == "2,0с", "cast delay must use the new API end time")

unitCasts.target = nil
unitChannels.target = {name="Drain", icon="Interface\\Icons\\Drain", startMS=10000, endMS=15000, protected=true}
clockTime = 12
driver:OnUpdate(0.001)
assert(bar.nameText.text == "Drain" and bar.timeText.text == "3,0с" and math.abs(bar.value-0.6)<0.000001)
clockTime = 13
driver:OnUpdate(0.001)
assert(math.abs(bar.value-0.4)<0.000001 and bar.notInterruptible, "channels should shrink and retain the API interruptibility flag")

-- Cancellation wins over a stale shown native frame; native art stays blank.
unitChannels.target = nil
driver:OnUpdate(0.001)
assert(not bar:IsShown() and first.cast.alpha == 0 and first.castBorder.alpha == 0, "cancelled cast or native leftovers remain visible")
unitCasts.target = {name="Fireball", icon="Interface\\Icons\\Fireball", startMS=13000, endMS=14000}
clockTime = 14
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "expired API cast must not survive at its end time")

-- The new target token can arrive before native alpha changes.
clockTime = 15
unitGUIDs.target = "CASTER-B"
unitCasts.target = {name="Heal", icon="Interface\\Icons\\Heal", startMS=15000, endMS=18000}
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "new target spell must not be shown on the previous same-name caster")
first.alpha, second.alpha = 0.6, 1
driver:OnUpdate(0.001)
driver:OnUpdate(0.001)
local secondBar = second.health.bars[1].castBar
assert(secondBar and secondBar:IsShown() and secondBar.nameText.text == "Heal")

-- Exact mouseover data can show another caster without selecting it.
first.highlight:Show()
mouseoverName, mouseoverAttackable, unitGUIDs.mouseover = "Same caster", true, "CASTER-A"
unitCasts.mouseover = {name="Frostbolt", icon="Interface\\Icons\\Frostbolt", startMS=15000, endMS=17500}
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text == "Frostbolt" and secondBar.nameText.text == "Heal")

-- Contradictory token evidence must not borrow another unit's casting data.
first.alpha, second.alpha = 1, 0.6
unitGUIDs.target = "CASTER-A"
unitGUIDs.mouseover = "CASTER-B"
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "conflicting identity rendered a guessed spell")
unitGUIDs.target, unitGUIDs.mouseover = nil, nil
targetName, targetAttackable, mouseoverName, mouseoverAttackable = nil, false, nil, false
unitCasts.target, unitCasts.mouseover = nil, nil
first.highlight:Hide()

-- Native fallback copies only facts available from the frame, not fake seconds.
-- Let the previously observed Frostbolt finish before simulating a new native spell.
clockTime = 18
first.cast.visible = true
first.cast.minimum, first.cast.maximum, first.cast.value = 0, 100, 25
first.cast.spellLabel = {visible=true, GetObjectType=function() return "FontString" end,
    GetText=function() return "Native spell" end, IsShown=function(self) return self.visible end}
driver:OnUpdate(0.001)
assert(bar:IsShown() and math.abs(bar.value-0.25)<0.000001 and bar.nameText.text == "Native spell" and bar.timeText.text == "")
first.castIcon:Hide()
first.cast.spellLabel.visible = false
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text == "" and not bar.iconFrame:IsShown(), "hidden native regions must not supply stale spell metadata")
first.cast.spellLabel = nil
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.nameText.text == "" and bar.timeText.text == "", "fallback retained a prior unit's spell or invented seconds")
first.cast.maximum = 0
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "unready native range must not divide by zero")
first.cast.maximum = 100
first.cast:Hide()
driver:OnUpdate(0.001)
assert(not bar:IsShown(), "hidden native fallback must hide the replacement")

first.cast.visible = true
first.cast.maximum = 100
first.cast.value = 50
driver:OnUpdate(0.001)
assert(bar:IsShown())
local roundedFill, roundedTrack, roundedBorder = bar.fillArtwork, bar.trackArtwork, bar.borderArtwork
local textureCount = #bar.textures
first.cast.value = 0
driver:OnUpdate(0.001)
assert(bar:IsShown() and bar.value == 0 and roundedFill.width == 0)
for _, piece in ipairs(roundedFill) do assert(not piece:IsShown(), "zero native cast value left a visible progress cap") end
first.cast.value = 0.1
driver:OnUpdate(0.001)
assert(math.abs(roundedFill.width - 0.0891) < 0.000001 and math.abs(roundedFill[1].width - 0.0891) < 0.000001,
    "tiny cast progress must crop the leading silhouette rather than round the internal edge")
assert(not roundedFill[2]:IsShown() and not roundedFill[5]:IsShown() and not roundedFill[8]:IsShown())
first.cast.value = 200
first.health.width = 200
driver:OnUpdate(0.2)
assert(bar.width == 162 and roundedFill.width == 162 and roundedTrack.width == 162 and roundedBorder.width == 164,
    "cast resize must update progress, track and border together and clamp over-range values")
first.cast.value = -10
driver:OnUpdate(0.001)
for _, piece in ipairs(roundedFill) do assert(not piece:IsShown(), "negative native cast value painted progress") end
first.cast.value = 50
first.health.width = 110
driver:OnUpdate(0.2)
assert(bar.fillArtwork == roundedFill and bar.trackArtwork == roundedTrack and bar.borderArtwork == roundedBorder
    and #bar.textures == textureCount and math.abs(roundedFill.width - 44.55) < 0.000001,
    "cast progress must reuse textures after hiding zero progress and resizing")
first.visible = false
first:OnHide()
assert(not bar:IsShown() and first.cast.alpha == 0 and first.castBorder.alpha == 0, "plate disappearance restored old cast art")
first.cast:SetAlpha(1)
first.cast:Show()
assert(first.cast.alpha == 0 and first.castBorder.alpha == 0)
first.visible = true
first.health.color = {0, 1, 0}
first:OnShow()
driver:OnUpdate(0.2)
assert(not bar:IsShown() and first.cast.alpha == 1 and first.castBorder.alpha == 1 and first.castIcon.alpha == 1, "friendly reuse must restore native cast art")
first.cast:SetAlpha(0.8)
assert(first.cast.alpha == 0.8, "cast suppression hook is still active after friendly restore")

for _, plate in ipairs(children) do plate.visible=false; plate:OnHide() end
local freshA = makePlate({1,0,0},true,false,"Unseen caster")
local freshB = makePlate({1,0,0},true,false,"Unseen caster")
freshB.alpha = 0.6
children={freshA,freshB}
clockTime=20
targetName,targetAttackable,unitGUIDs.target="Unseen caster",true,"FRESH-B"
unitCasts.target={name="Initial B",icon="Interface\\Icons\\InitialB",startMS=20000,endMS=23000}
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.2)
local freshHP=freshA.health.bars[1]
assert(not freshHP.castBar or not freshHP.castBar:IsShown(), "first ambiguous observation bound B's GUID to the old bright plate A")
freshA.alpha,freshB.alpha=0.6,1
driver:OnUpdate(0.001)
driver:OnUpdate(0.001)
assert(freshB.health.bars[1].castBar:IsShown() and freshB.health.bars[1].castBar.nameText.text=="Initial B", "stabilized target B could not acquire its own castbar")

for _, plate in ipairs(children) do plate.visible=false; plate:OnHide() end
local freshC = makePlate({1,0,0},true,false,"Unseen hover")
local freshD = makePlate({1,0,0},true,false,"Unseen hover")
children={freshC,freshD}
targetName,targetAttackable,unitGUIDs.target,unitCasts.target=nil,false,nil,nil
mouseoverName,mouseoverAttackable,unitGUIDs.mouseover="Unseen hover",true,"FRESH-D"
unitCasts.mouseover={name="Hover D",icon="Interface\\Icons\\HoverD",startMS=20000,endMS=23000}
freshC.highlight:Show()
driver:OnEvent("UPDATE_MOUSEOVER_UNIT")
driver:OnUpdate(0.2)
assert(not freshC.health.bars[1].castBar or not freshC.health.bars[1].castBar:IsShown(), "initial stale highlight supplied another caster's GUID")
freshC.highlight:Hide(); freshD.highlight:Show()
driver:OnUpdate(0.001)
driver:OnUpdate(0.001)
assert(freshD.health.bars[1].castBar:IsShown() and freshD.health.bars[1].castBar.nameText.text=="Hover D")
""")
print("PASS: Lua 5.1; cast/channel timing, delay, cancellation/end, native fallback, target identity races, mouseover, all cast-art transitions and unchanged HP.")
