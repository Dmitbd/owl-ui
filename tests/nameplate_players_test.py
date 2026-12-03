"""Enemy player class-coloured plates must be styled before target/mouseover."""
import runpy
from pathlib import Path

lua = runpy.run_path(str(Path(__file__).with_name("nameplate_ui_test.py")))["lua"]
lua.execute(r"""
for _, plate in ipairs(children) do plate.visible=false; if plate.OnHide then plate:OnHide() end end
fontFailures=nil
targetName,targetAttackable,targetReaction,unitGUIDs.target=nil,false,nil,nil
mouseoverName,mouseoverAttackable,mouseoverReaction,unitGUIDs.mouseover=nil,false,nil,nil
-- FrameXML 12340 Constants.lua, including the original Wrath mage/warlock RGB.
RAID_CLASS_COLORS = {
    HUNTER={r=.67,g=.83,b=.45}, WARLOCK={r=.58,g=.51,b=.79},
    PRIEST={r=1,g=1,b=1}, PALADIN={r=.96,g=.55,b=.73},
    MAGE={r=.41,g=.8,b=.94}, ROGUE={r=1,g=.96,b=.41},
    DRUID={r=1,g=.49,b=.04}, SHAMAN={r=0,g=.44,b=.87},
    WARRIOR={r=.78,g=.61,b=.43}, DEATHKNIGHT={r=.77,g=.12,b=.23},
}
local expectedClassColors={
    WARRIOR={185,154,124}, PALADIN={204,128,158}, HUNTER={145,171,112},
    ROGUE={217,196,92}, PRIEST={216,216,207}, DEATHKNIGHT={182,65,83},
    SHAMAN={78,127,168}, MAGE={112,181,196}, WARLOCK={149,128,186}, DRUID={181,110,69},
}
local function assertClassColor(plate,bar)
    local expected=expectedClassColors[plate.class]
    for channel=1,3 do
        assert(math.abs(bar.color[channel]-expected[channel]/255)<0.000001,
            plate.class..": HP must use the project's shared class palette")
    end
end
children={}
for class, color in pairs(RAID_CLASS_COLORS) do
    local plate=makePlate({color.r,color.g,color.b},true,false,"Player-"..class)
    plate.class=class
    children[#children+1]=plate
end
driver:OnUpdate(0.001)
for _, plate in ipairs(children) do
    local bar=plate.health.bars[1]
    assert(bar and bar:IsShown() and bar.height==8 and bar.borderArtwork and bar.fill.alpha==0,
        plate.class..": first appearance without unit used the old frame")
    assert(math.abs(bar.width-89.1)<0.000001 and bar.anchor[5]==10)
    assert(not plate.name:IsShown() and not plate.level:IsShown(),plate.class..": name/level not suppressed")
    assertClassColor(plate,bar)
    assert(plate.border.alpha==0 and plate.cast.alpha==0)
end
local player=children[1]
local bar=player.health.bars[1]
mouseoverName,mouseoverAttackable,mouseoverReaction,unitGUIDs.mouseover="Player-"..player.class,true,2,"ENEMY-PLAYER"
player.highlight:Show()
driver:OnUpdate(0.2)
assert(player.health.bars[1]==bar and #player.health.bars==1 and bar:IsShown(),"first hover replaced the layout")
assertClassColor(player,bar)
mouseoverName,mouseoverAttackable,mouseoverReaction,unitGUIDs.mouseover=nil,false,nil,nil
player.highlight:Hide()
driver:OnUpdate(0.2)
assert(bar:IsShown())
assertClassColor(player,bar)
targetName,targetAttackable,targetReaction,unitGUIDs.target="Player-"..player.class,true,2,"ENEMY-PLAYER"
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.2)
assertClassColor(player,bar)
assert(findArrow(bar, "left").visible,"selected player lost target arrows")
targetName,targetAttackable,targetReaction,unitGUIDs.target=nil,false,nil,nil
driver:OnEvent("PLAYER_TARGET_CHANGED")
driver:OnUpdate(0.001)
assertClassColor(player,bar)
assert(not findArrow(bar, "left").visible)
player.visible=false; player:OnHide()
assert(not bar:IsShown() and player.border.alpha==0 and player.name.alpha==0)
player.visible=true; player:OnShow()
driver:OnUpdate(0.001)
assert(bar:IsShown() and not player.level:IsShown())
assertClassColor(player,bar)

-- The native blue friendly-player signal retains the existing friendly layout.
player.health.color={0,0,1}
driver:OnUpdate(0.2)
assert(not bar:IsShown() and player.name:IsShown() and player.level:IsShown(),"friendly reuse was changed")
local c=RAID_CLASS_COLORS[player.class]
player.health.color={c.r+.002,c.g-.002,c.b+.002}
driver:OnUpdate(0.2)
assert(bar:IsShown() and not player.name:IsShown() and not player.level:IsShown(),"rounded class colour was missed")
assertClassColor(player,bar)
assert(RAID_CLASS_COLORS.HUNTER.r==.67 and RAID_CLASS_COLORS.DRUID.g==.49,"native class table was overwritten")

local enemyNPC=makePlate({1,0,0},true,false,"Class palette red NPC")
local neutralNPC=makePlate({1,1,0},true,false,"Class palette yellow NPC")
children[#children+1]=enemyNPC; children[#children+1]=neutralNPC
driver:OnUpdate(0.2)
assert(enemyNPC.health.bars[1].color[1]==199/255 and enemyNPC.health.bars[1].color[2]==64/255)
assert(neutralNPC.health.bars[1].color[1]==217/255 and neutralNPC.health.bars[1].color[2]==196/255,
    "NPC reaction colours were replaced by class colours")
""")
print("PASS: Lua 5.1; shared class palette for all 10 Wrath classes before hover/target, lifecycle, friendly reuse, NPC reactions and unchanged HP geometry.")
