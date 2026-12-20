-- GigaTest: many small tests in one mod, for what the design doc still lists as untried. The first time you open the
-- mission map or your inventory, each step below runs once, in order, and writes what it found to files beside
-- enabled.txt: results.txt (the summary), items.txt, trials.txt, attributes.txt, effects.txt.
-- Before a step runs, it is noted in tried.txt, so a step that crashes the game is never repeated. steps.txt lists the
-- steps with on or off beside each: change one to off to skip it. Steps that change your character are marked.
-- Hooks only: no key binds, no loops.

local UEHelpers = require("UEHelpers")
local folder = debug.getinfo(1, "S").source:sub(2):gsub("Scripts[/\\]+main%.lua$", "")

local function out(file, text)
    local handle = io.open(folder .. file, "a")
    if handle then handle:write(text, "\n"); handle:close() end
end
local function say(text) print("[GigaTest] " .. text .. "\n"); out("results.txt", text) end
local function valid(object) return object ~= nil and object:IsValid() end
local function shown(value)
    local ok, text = pcall(function() return type(value) == "userdata" and value:ToString() or tostring(value) end)
    return ok and text or "?"
end
local function read(path)
    local handle = io.open(folder .. path, "r")
    if not handle then return nil end
    local text = handle:read("*a"):gsub("\r", "")
    handle:close()
    return text
end

local EFFECTS = { 
    "AcceleratingBaseGameplayEffect", "AcceleratingLevelOneGameplayEffect", "AcceleratingLevelThreeGameplayEffect", "AcceleratingLevelTwoGameplayEffect",
    "AcceleratingMobGameplayEffect", "AcrobatGameplayEffect", "AllyDamageBoostGameplayEffect", "AncientEnchantedGameplayEffect",
    "AncientGuardianBeamGameplayEffect", "AncientGuardianThornsDamageGameplayEffect", "AoeAttackDamageGameplayEffect", "AppleHealingGameplayEffect",
    "ArchBeamDamageGameplayEffect", "AreaBuffGameplayEffect", "ArmorDamageItemPowerGameplayEffect", "ArmorHealingItemPowerGameplayEffect",
    "ArrowCraftingGameplayEffect", "ArrowCraftingItemPowerGameplayEffect", "ArrowCraftingRangedWeaponPowerGameplayEffect", "ArtifactChargeGameplayEffect",
    "AttackStaggerGameplayEffect", "BackstabbersBrewGameplayEffect", "BagOfSoulsGameplayEffect", "BardGarbIdleGameplayEffect",
    "BardGarbUnique1IdleGameplayEffect", "BarrierGameplayEffect", "BarrierRegenGameplayEffect", "BarrierRegenerationGameplayEffect",
    "BaseDifficultyGameplayEffect", "BaseGenerateSoulsGameplayEffect", "BaseItemDamageGameplayEffect", "BaseProjectileDamageGameplayEffect",
    "BeamDamageGameplayEffect", "BeastBossDamageBoostGameplayEffect", "BeastBurstExplosionGameplayEffect", "BeastSurgeGameplayEffect",
    "BeekeeperGameplayEffect", "BlastGameplayEffect", "BlindGameplayEffect", "BlindProjectileDamageGameplayEffect",
    "BootsOfSwiftnessGameplayEffect", "BowsBoonGameplayEffect", "BoxOfHeartsGameplayEffect", "BreadHealingGameplayEffect",
    "BubbledDamageGameplayEffect", "BubbledGameplayEffect", "BurningBrewPotionDamageGameplayEffect", "BurningBrewPotionGameplayEffect",
    "BurningDamageGameplayEffect", "BurningOilVialGameplayEffect", "CaveSpiderPoisonedGameplayEffect", "CelerityGameplayEffect",
    "ChainLightningDamageGameplayEffect", "ChainsGameplayEffect", "ChargedRedstoneMineDamageGameplayEffect", "ChargingAccelerationBaseGameplayEffect",
    "ChargingAccelerationChargeGameplayEffect", "ChillingGameplayEffect", "ChorusFruitHealingGameplayEffect", "CogCrossBowChargeGameplayEffect",
    "ConduitSpeedBoostGameplayEffect", "CooldownGameplayEffect", "CorpseAttractorHealGameplayEffect", "CorruptedBeaconDamageGameplayEffect",
    "CorruptedBeaconGameplayEffect", "CowardiceGameplayEffect", "CurrentImmunityGameplayEffect", "CurrentPushVolumeGameplayEffect",
    "CurrentResistanceGameplayEffect", "DamageAbsorptionGameplayEffect", "DamageCounterGameplayEffect", "DamageSelfGameplayEffect",
    "DamageSynergyGameplayEffect", "DamageWeakeningGameplayEffect", "DeathBarterActiveGameplayEffect", "DeathBarterChargingGameplayEffect",
    "DeathBarterChargingLevelOneGameplayEffect", "DeathBarterChargingLevelThreeGameplayEffect", "DeathBarterChargingLevelTwoGameplayEffect", "DeathBarterInvulnerabilityGameplayEffect",
    "DeathBarterReviveGameplayEffect", "DeathCapMushroomGameplayEffect", "DefenceGameplayEffect", "DefensePotionGameplayEffect",
    "DeflectingGameplayEffect", "DenseBrewPotionGameplayEffect", "DodgeCooldownIncreaseGameplayEffect", "DodgeInvulnerabilityGameplayEffect",
    "DodgeRechargingGameplayEffect", "DodgeRootGameplayEffect", "DodgeRootPoisonGameplayEffect", "DodgeRootVisualGameplayEffect",
    "DodgeSpeedIncreaseGameplayEffect", "DolphinsGraceGameplayEffect", "DoubleDamageGameplayEffect", "DrowningGameplayEffect",
    "DrowningUIGameplayEffect", "DynamoGameplayEffect", "DynamoMeleeGameplayEffect", "DynamoRangedGameplayEffect",
    "ElderGuardianBeamGameplayEffect", "ElectrifiedDamageGameplayEffect", "ElementalDamageIncreaseGameplayEffect", "ElytaDiveImpactDamageGameplayEffect",
    "EmeraldDivinationGameplayEffect", "EmeraldShieldGameplayEffect", "EnchantedGameplayEffect", "EnchantedHpBoostGameplayEffect",
    "EnchantedNoFXGameplayEffect", "EnduranceRecoveryGameplayEffect", "EnvironmentalProtectionGameplayEffect", "ExplodingDamageGameplayEffect",
    "ExplorerGameplayEffect", "ExplosionImpactGameplayEffect", "FallResistanceGameplayEffect", "FallingIceDamageGameplayEffect",
    "FastAttackGameplayEffect", "FinalShoutGameplayEffect", "FireAspectGameplayEffect", "FireTouchedGameplayEffect",
    "FireTrailDamageGameplayEffect", "FireTrailSpeedGameplayEffect", "FireworkBombGameplayEffect", "FleeGameplayEffect",
    "FoodHealingGameplayEffect", "FreezeRespawnGameplayEffect", "FreezingGameplayEffect", "FrenziedGameplayEffect",
    "FrozenSolidGameplayEffect", "GenerateSoulsGameplayEffect", "GhostCloakGameplayEffect", "GhostDodgeGameplayEffect",
    "GhostFormBaseGameplayEffect", "GhostLeapGameplayEffect", "GravityImmunityGameplayEffect", "GrowAttackBuffGameplayEffect",
    "GuardianBeamGameplayEffect", "GuardianEyeChargeGameplayEffect", "GuardianEyeDamageGameplayEffect", "GuardianEyeGameplayEffect",
    "GuardingStrikeGameplayEffect", "HarvesterDamageGameplayEffect", "HealBarrierGameplayEffect", "HealSelfGameplayEffect",
    "HealingAuraGameplayEffect", "HealthPotionGameplayEffect", "HealthPotionNoCueGameplayEffect", "HealthRegenerationGameplayEffect",
    "HeavyweightGameplayEffect", "HoldingBreathGameplayEffect", "HugeGameplayEffect", "IcePotionGameplayEffect",
    "ImmunityBoostGameplayEffect", "InfiniteInvulnerabilityGameplayEffect", "InstantTransmissionGameplayEffect", "InvisibilityFadeGameplayEffect",
    "InvisibilityGameplayEffect", "InvulnerableGameplayEffect", "InvulnerableNoCueGameplayEffect", "ItemCooldownDecreaseGameplayEffect",
    "ItemDamageBoostGameplayEffect", "JungleAbominationInvulnerabilityGameplayEffect", "JunglePoisonGameplayEffect", "KillGameplayEffect",
    "LavaGameplayEffect", "LeechingGameplayEffect", "LevitationFallGameplayEffect", "LevitationGameplayEffect",
    "LevitationImmunityGameplayEffect", "LevitationReadyGameplayEffect", "LifeStealAuraGameplayEffect", "LifestealGameplayEffect",
    "LightningTouchedGameplayEffect", "MaxHealthItemPowerGameplayEffect", "MeleeAttackSpeedBoostGameplayEffect", "MeleeChainLightningDamageGameplayEffect",
    "MeleeDamageBoostGameplayEffect", "MeleeDamageGameplayEffect", "MeleeDamageItemPowerGameplayEffect", "MeleeHealingItemPowerGameplayEffect",
    "MobDrowningGameplayEffect", "MobMashGameplayEffect", "MobMashShockwaveDamageGameplayEffect", "MobSummonGameplayEffect",
    "MobSummonItemGameplayEffect", "MobWaterBreathingGameplayEffect", "ModifySoulsGameplayEffect", "MountaineerWindImmunityGameplayEffect",
    "MountaineerWindResistanceGameplayEffect", "MoveSpeedAuraGameplayEffect", "MoveSpeedReductionGameplayEffect", "MultiDodgeIncreamentDodgeGameplayEffect",
    "MultiDodgeMaxDodgesGameplayEffect", "NoOnwerProjectileDamageGameplayEffect", "NormalDifficultyGameplayEffect", "PainCycleBuffGameplayEffect",
    "PainCycleDrainGameplayEffect", "PainCycleStackerGameplayEffect", "PassiveRegenerationGameplayEffect", "PercentageHealthDrainGameplayEffect",
    "PetGameplayEffect", "PillarVoidBlastGameplayEffect", "PlayerDifficultyGameplayEffect", "PlayerIdleGameplayEffect",
    "PoisonArrowGameplayEffect", "PoisonCloudDamageGameplayEffect", "PoisonItemCloudDamageGameplayEffect", "PoisonMeleeCloudDamageGameplayEffect",
    "PoisonRangedCloudDamageGameplayEffect", "PoisonTouchedGameplayEffect", "PorkHealingGameplayEffect", "PotionCooldownDecreaseGameplayEffect",
    "PotionFortificationGameplayEffect", "PotionGameplayEffect", "PowerGameplayEffect", "ProtectingGameplayEffect",
    "PunchGameplayEffect", "PushVolumeImmunityGameplayEffect", "QuickGameplayEffect", "RadianceGameplayEffect",
    "RadianceMeleeGameplayEffect", "RadianceRangedGameplayEffect", "RampagingGameplayEffect", "RangedChainLightningDamageGameplayEffect",
    "RangedDamageBoostGameplayEffect", "RangedDamageItemPowerGameplayEffect", "RangedHealingItemPowerGameplayEffect", "RangedHitGameplayEffect",
    "RapidFireGameplayEffect", "RawHealSelfGameplayEffect", "RecklessGameplayEffect", "RegenerationGameplayEffect",
    "ResonantGameplayEffect", "RespawnGameplayEffect", "ResurrectionSurgeGameplayEffect", "ReviveFriendGameplayEffect",
    "ReviveGameplayEffect", "ReviveNoCueGameplayEffect", "RollChargeGameplayEffect", "RollingFortressGameplayEffect",
    "RushdownGameplayEffect", "SPlashSlowingPotionGameplayEffect", "SalmonHealingGameplayEffect", "SatchelOfTheElementsBurningGameplayEffect",
    "SatchelOfTheElementsLightningStrikeGameplayEffect", "SetHealthThresholdGameplayEffect", "ShadowFeastGameplayEffect", "ShadowFlashGameplayEffect",
    "ShadowSplinterGameplayEffect", "SharedPainDamageGameplayEffect", "SharpnessGameplayEffect", "ShieldingGameplayEffect",
    "ShockWebGameplayEffect", "ShockwaveDamageGameplayEffect", "ShulkerGuardGameplayEffect", "SlowImmunityGameplayEffect",
    "SlowResistanceGameplayEffect", "SoulGatheringBoostGameplayEffect", "SoulGatheringGameplayEffect", "SoulHealGameplayEffect",
    "SoulLanterenTeleportGameplayEffect", "SoulTouchedGameplayEffect", "SpecialDifficultyGameplayEffect", "SpeedSynergyGameplayEffect",
    "SpinWheelGameplayEffect", "SpiritSpeedGameplayEffect", "SpongeStrikeDamageGameplayEffect", "SporeGrenadeGameplayEffect",
    "StaggerGameplayEffect", "StrengthPotionGameplayEffect", "StunImmunityGameplayEffect", "SuddenDeathDamageGameplayEffect",
    "SuddenDeathOceansDamageGameplayEffect", "SummonedMobGameplayEffect", "SuperbDamageAbsorptionGameplayEffect", "SuppressRollModeGameplayEffect",
    "SweetBerryHealingGameplayEffect", "SweetBerrySwiftnessGameplayEffect", "SwiftfootedGameplayEffect", "SwiftnessPotionGameplayEffect",
    "SwirlingDamageGameplayEffect", "TNTBoxDamageGameplayEffect", "TaggedGameplayEffect", "TargetingStrikeDamageItemGameplayEffect",
    "TargetingStrikeItemGameplayEffect", "TempoTheftGameplayEffect", "TemporaryStunimmunityGameplayEffect", "ThornsDamageGameplayEffect",
    "ThriveUnderPressureGameplayEffect", "ThunderingAoeDamageGameplayEffect", "ThunderingAoeRangedDamageGameplayEffect", "TormentProjectileGameplayEffect",
    "TotemOfRegenerationGameplayEffect", "TotemOfShielding_Unique1DamageGameplayEffect", "TotemOfSpiritProtectionGameplayEffect", "TotemOfSpiritProtectionReviveGameplayEffect",
    "ToxicWaterDamageGameplayEffect", "TrapDamageGameplayEffect", "TridentDamageGameplayEffect", "TropicalFishHealingGameplayEffect",
    "TropicalFishOxygenGameplayEffect", "TwistingVineDamageGameplayEffect", "TwistingVineUniqueDamageGameplayEffect", "UnderwaterImmunityGameplayEffect",
    "UpdraftGameplayEffect", "UpdraftImmunityGameplayEffect", "UpdraftTomeGameplayEffect", "UpdraftTomeImmunityGameplayEffect",
    "UpdraftTomeTargetGameplayEffect", "VesselTrailDamageGameplayEffect", "VesselTrailSpeedGameplayEffect", "VoidBlastGameplayEffect",
    "VoidBlockDamageGameplayEffect", "VoidBlockDurationExtenderGameplayEffect", "VoidBlockGameplayEffect", "VoidBlockMagnitudeExtenderGameplayEffect",
    "VoidBlockSlowdownGameplayEffect", "VoidLiquidDamageGameplayEffect", "VoidLiquidDurationExtenderGameplayEffect", "VoidLiquidGameplayEffect",
    "VoidLiquidMagnitudeExtenderGameplayEffect", "VoidLiquidSlowdownGameplayEffect", "VoidStrikeGameplayEffect", "VoidStrikeImmunityGameplayEffect",
    "VoidStrikeMagnitudeExtenderGameplayEffect", "VoidStrikePinnacleTimeGameplayEffect", "WaterBreathingGameplayEffect", "WaterBreathingPotionGameplayEffect",
    "WaterGameplayEffect", "WeakenGameplayEffect", "WickedWraithVulnerableGameplayEffect", "WildRageGameplayEffect",
    "WindBowGameplayEffect", "WindHornSlowGameplayEffect", "WindImmunityGameplayEffect", "WindPushVolumeGameplayEffect",
    "WindResistanceGameplayEffect", "WitherApplierGameplayEffect", "WitherGameplayEffect", "WorldDamageGameplayEffect",
}
local WALLET_IDS = { "Emerald", "Gold", "Ruby", "Diamond", "Lapis", "EnderEye", "Soul" }

-- ---- which steps run -------------------------------------------------------------------------------------------
local STEPS = {}          -- { name, work, changes you, on by default }
local function step(name, changes, default, work) STEPS[#STEPS + 1] = { name, work, changes, default } end

local function marked(name)
    return ("\n" .. (read("tried.txt") or "")):find("\n" .. name .. "\n", 1, true) ~= nil
end
local function mark(name)
    local handle = io.open(folder .. "tried.txt", "a")
    if not handle then return false end
    handle:write(name, "\n"); handle:close()
    return true
end

-- ---- read-only steps ---------------------------------------------------------------------------------------------
local function pawnParts(pawn)
    local stash = pawn.ItemStashComponent
    if not valid(stash) then error("no stash") end
    return stash
end

local function describeItem(item)
    local data = item.Item
    local list = {}
    data.Enchantments:ForEach(function(_, element)
        local e = element:get()
        list[#list + 1] = string.format("%s/L%s/cat%s/src%s/pts%s", tostring(e.TypeID), tostring(e.Level),
            tostring(e.Category), tostring(e.Source), tostring(e.InvestedPoints))
    end)
    return string.format("%s power=%.4f rarity=%s enchants=[%s] armorProps=%d gilded=%s", shown(data.ItemId.SerializedId),
        data.ItemPower, tostring(data.Rarity), table.concat(list, "; "), data.ArmorProperties:GetArrayNum(),
        tostring(data.bHasNetherite))
end

step("items", false, true, function(pawn)
    local stash = pawnParts(pawn)
    local count = 0
    stash.InventorySlots:ForEach(function(i, element)
        local slot = element:get()
        if valid(slot) and valid(slot.Item) then
            count = count + 1
            out("items.txt", "inventory " .. i .. ": " .. describeItem(slot.Item))
        end
    end)
    stash.EquipmentSlots:ForEach(function(key, element)
        local slot = element:get()
        if valid(slot) and valid(slot.Item) then
            out("items.txt", "equipped slot " .. shown(key:get()) .. ": " .. describeItem(slot.Item))
        end
    end)
    local ok, why = pcall(function()
        stash.DefaultItems:ForEach(function(key, element)
            out("items.txt", "default item for slot " .. shown(key:get()) .. ": " .. shown(element:get().ItemId.SerializedId))
        end)
    end)
    if not ok then out("items.txt", "default items not readable: " .. tostring(why)) end
    say("items: " .. count .. " carried, written to items.txt")
end)

step("wallet", false, true, function(pawn)
    local wallet = pawn.WalletComponent
    local parts = {}
    for _, name in ipairs(WALLET_IDS) do
        local ok, balance = pcall(function() return wallet:Balance({ SerializedId = FName(name) }) end)
        parts[#parts + 1] = name .. "=" .. (ok and tostring(balance) or "error")
    end
    say("wallet: " .. table.concat(parts, ", "))
end)

step("attributes", false, true, function(pawn)
    local sets = 0
    pawn.AbilitySystem.SpawnedAttributes:ForEach(function(_, element)
        local set = element:get()
        if not valid(set) then return end
        sets = sets + 1
        local class = set:GetClass()
        local parts = {}
        class:ForEachProperty(function(property)
            local name = property:GetFName():ToString()
            local ok, value = pcall(function()
                local data = set[name]
                return type(data) == "userdata" and data.CurrentValue or data
            end)
            if ok and type(value) == "number" then parts[#parts + 1] = string.format("%s=%.4g", name, value) end
        end)
        out("attributes.txt", class:GetFName():ToString() .. ": " .. table.concat(parts, ", "))
    end)
    say("attributes: " .. sets .. " sets written to attributes.txt")
end)

local function pairsOf(map)
    local parts = {}
    map.pairs:ForEach(function(_, entry) parts[#parts + 1] = shown(entry:get().Key) .. "=" .. shown(entry:get().Value) end)
    return table.concat(parts, ", ")
end

step("trials", false, true, function()
    for _, holder in ipairs({ { "GameBP", "mTrialDefs" }, { "TrialsProvider", "CachedTrialDefs" } }) do
        local found = FindFirstOf(holder[1])
        if valid(found) then
            local count = 0
            found[holder[2]].trialDefs:ForEach(function(_, entry)
                count = count + 1
                local trial = entry:get()
                local rewards = {}
                trial.rewards:ForEach(function(_, reward) rewards[#rewards + 1] = "{" .. pairsOf(reward:get()) .. "}" end)
                out("trials.txt", string.format("%s #%d: level=%s id=%s type=%s theme=%s extra=%s | rewards %s | modifiers %s",
                    holder[1], count, shown(trial.Level), shown(trial.ID), shown(trial.Type), shown(trial.Theme),
                    shown(trial.ExtraChallenge), table.concat(rewards, " "), pairsOf(trial.Modifiers)))
            end)
            say("trials: " .. holder[1] .. " holds " .. count)
        else
            say("trials: " .. holder[1] .. " not found")
        end
    end
end)

step("effects", false, true, function()
    local began, read_, stopped = os.clock(), 0, nil
    for i, name in ipairs(EFFECTS) do
        if os.clock() - began > 20 then stopped = i; break end
        local effect = StaticFindObject("/Script/Dungeons.Default__" .. name)
        if valid(effect) then
            read_ = read_ + 1
            local mods = {}
            pcall(function()
                effect.Modifiers:ForEach(function(_, element)
                    local m = element:get()
                    local ok, text = pcall(function()
                        local magnitude = m.ModifierMagnitude
                        return string.format("%s op%s %s(%s)", shown(m.Attribute.AttributeName), tostring(m.ModifierOp),
                            tostring(magnitude.MagnitudeCalculationType), tostring(magnitude.ScalableFloatMagnitude.Value))
                    end)
                    mods[#mods + 1] = ok and text or "?"
                end)
            end)
            local length = "?"
            pcall(function()
                length = string.format("policy%s %s(%s)", tostring(effect.DurationPolicy),
                    tostring(effect.DurationMagnitude.MagnitudeCalculationType),
                    tostring(effect.DurationMagnitude.ScalableFloatMagnitude.Value))
            end)
            out("effects.txt", name .. " | " .. length .. " | " .. table.concat(mods, "; "))
        end
    end
    say("effects: " .. read_ .. " read" .. (stopped and (", stopped at " .. stopped .. " after 20 s") or "") .. ", in effects.txt")
end)

-- ---- steps that change your character ----------------------------------------------------------------------------------
local function enchantId(name)
    local found = nil
    StaticFindObject("/Script/Dungeons.EEnchantmentTypeID"):ForEachName(function(label, value)
        if label:ToString():match("([^:]+)$") == name then found = value end
    end)
    return found
end

step("enchanted_item", true, true, function(pawn)
    local stash = pawnParts(pawn)
    local source = nil
    stash.EquipmentSlots:ForEach(function(key, element)
        if key:get() == 3 and valid(element:get().Item) then source = element:get().Item.Item end    -- the melee weapon
    end)
    if not source then error("no melee weapon equipped to copy") end
    local sharp = enchantId("Sharpness")
    if not sharp then error("no Sharpness in the game's list") end
    local category, origin = 0, 0
    source.Enchantments:ForEach(function(_, element)
        category, origin = element:get().Category, element:get().Source
        return true
    end)
    local power = source.ItemPower * 2
    say(string.format("enchanted_item: copying '%s', power %.4f -> %.4f, adding Sharpness (id %s) level 2, category %s source %s",
        shown(source.ItemId.SerializedId), source.ItemPower, power, tostring(sharp), tostring(category), tostring(origin)))
    stash:ClientAddItem({ ItemId = { SerializedId = FName(shown(source.ItemId.SerializedId)) }, ItemPower = power,
        Rarity = source.Rarity, Enchantments = { { TypeID = sharp, Level = 2, Category = category, Source = origin, InvestedPoints = 0 } } })
    say("enchanted_item: added. Look in your inventory for a second copy of the weapon with Sharpness II.")
end)

step("new_currency", true, true, function(pawn)
    local wallet = pawn.WalletComponent
    local ruby = { SerializedId = FName("Ruby") }
    say("new_currency: Ruby balance before " .. tostring(wallet:Balance(ruby)))
    wallet:ClientAdd(ruby, 5, 0)
    say("new_currency: Ruby balance after adding 5: " .. tostring(wallet:Balance(ruby)))
    wallet:Deduct(ruby, 5)
    say("new_currency: Ruby balance after taking them back: " .. tostring(wallet:Balance(ruby)))
end)

-- ---- running them ------------------------------------------------------------------------------------------------------
local function settings()
    local text, wanted = read("steps.txt"), {}
    if text then
        for name, value in text:gmatch("([%w_]+)%s*=%s*(%a+)") do wanted[name] = value:lower() ~= "off" end
    else
        local lines = { "-- on or off for each step. Steps marked 'changes your character' write to your character." }
        for _, one in ipairs(STEPS) do
            lines[#lines + 1] = one[1] .. "=" .. (one[4] and "on" or "off") .. (one[3] and "   -- changes your character" or "")
        end
        local handle = io.open(folder .. "steps.txt", "w")
        if handle then handle:write(table.concat(lines, "\n"), "\n"); handle:close() end
    end
    return wanted, text ~= nil
end

local ran = false
local function run(why)
    if ran then return end
    local controller = UEHelpers.GetPlayerController()
    if not valid(controller) or not valid(controller.Pawn) then return end
    ran = true
    local wanted, fromFile = settings()
    say("-- " .. why .. " " .. os.date("%H:%M:%S"))
    for _, one in ipairs(STEPS) do
        local name = one[1]
        local on = fromFile and wanted[name] ~= false or (not fromFile and one[4])
        if not on then
            say(name .. ": off")
        elseif marked(name) then
            say(name .. ": already tried")
        elseif not mark(name) then
            say(name .. ": could not write tried.txt, not run")
        else
            local ok, problem = pcall(one[2], controller.Pawn)
            if not ok then say(name .. " failed: " .. tostring(problem)) end
        end
    end
    say("done")
end

for _, trigger in ipairs({ "OnMissionSelectOpened", "OnInventoryOpened" }) do
    local ok, problem = pcall(RegisterHook, "/Script/Dungeons.HintManager:" .. trigger, function()
        local fine, trouble = pcall(run, trigger)
        if not fine then say(trigger .. " failed: " .. tostring(trouble)) end
    end)
    if not ok then say("could not hook " .. trigger .. ": " .. tostring(problem)) end
end
say("ready")
