# Minecraft Dungeons 1 — Overhaul Project

**Project design report**  
**Last updated:** December 15, 2026  
**Status:** Concept development and technical investigation

---

## 1. Project Vision

The goal is to turn Minecraft Dungeons 1 into a substantially deeper action RPG while preserving the accessibility and pick-up-and-play nature of the original game.

The overhaul should address several fundamental weaknesses:

- Too many weapons and equipment combinations are ineffective compared with a small number of dominant builds.
- Difficulty is frequently undermined by powerful weapon and enchantment combinations.
- Ranged combat lacks sufficient variety and meaningful equipment support.
- Equipment progression relies heavily on randomness.
- Character progression has relatively little depth.
- The existing endgame offers limited reasons to continue playing once the campaign is completed.

The intention is not to turn Minecraft Dungeons into an unnecessarily complicated RPG. New mechanics should create meaningful decisions and interactions rather than adding layers of arbitrary statistics.

A major design principle is to make more existing equipment viable, introduce new mechanics where appropriate, and give players additional ways to develop their characters.

## 2. Weapon and Equipment Balance

### 2.1 Weapon balance philosophy

The current preference is to pursue **weapon evening** rather than wholesale flattening.

- **Evening:** Improve underperforming weapons until they become viable.
- **Flattening:** Reduce the effectiveness of dominant weapons.

Flattening is generally easier, but it risks making existing equipment feel worse. The preferred approach is to raise weaker weapons while selectively nerfing particularly excessive outliers.

The objective is to make weapon selection a meaningful choice rather than having a handful of weapons dominate almost every situation.

### 2.2 Ranged weapon overhaul

Ranged combat needs a broader rebalance involving several interconnected systems:

- Bow and crossbow weapon characteristics.
- Ranged-focused armor.
- Existing armor adjustments.
- Quiver artifacts.
- Generic ranged enchantments and effects.
- Weapon-specific roles and ammunition efficiency.

Simply increasing bow damage would not solve the underlying problem.

Potential weapon roles:

| Weapon category | Intended role |
|---|---|
| Power bows | High single-target damage, slower firing |
| Shortbows | Sustained damage and faster attacks |
| Longbows | Range and precision, weaker close-range handling |
| Crossbows | Consistent damage delivery |
| Explosive crossbows | Area damage and crowd control |
| Multishot crossbows | Broad coverage and group damage |
| Rapid-fire crossbows | Suppression and sustained attacks |
| Utility bows | Marking, debuffs and other support effects |

Two existing weapons illustrate the balance problem:

**Imploding Crossbow**

Its strength comes from combining crowd control, enemy grouping and area damage. It pulls enemies together and then delivers substantial explosion damage to everything caught in the effect.

The intention is to preserve its identity as a crowd-control weapon while reducing its ability to also eliminate entire groups effortlessly.

**Elite Power Bow**

Its strength comes from extremely high direct damage. Its identity should remain that of a powerful precision weapon, but with meaningful tradeoffs such as slower firing, weaker sustained damage output and limited area coverage.

### 2.3 Ranged armor and enchantments

Ranged combat should receive dedicated equipment support without making every ranged build dependent on a particular weapon.

Potential effects include:

- Faster draw speed.
- Improved ammunition conservation.
- Precision and marking bonuses.
- Quickdraw effects after dodging.
- Improved quiver effectiveness.
- Bonus damage against isolated or marked targets.
- Suppression and debuff effects.

Ranged equipment should also provide utility to melee builds. For example, a player could mark or weaken an enemy with a bow before engaging it in melee.

### 2.4 Quiver system

Quivers are an important part of the ranged overhaul.

Different ammunition types could provide specialized effects, including elemental damage, control effects, debuffs and other utility.

Different weapon categories could also interact with quiver ammunition differently, particularly regarding consumption rates.

The objective is to make quivers a meaningful part of ranged build construction rather than an afterthought.

## 3. Difficulty Rebalance

The overall game is considered too easy, particularly when using dominant weapon and enchantment combinations.

The solution should not simply be to increase enemy health, damage or population.

Potential difficulty improvements include:

- More intelligent enemy behavior.
- Better enemy compositions.
- Flanking and coordinated attacks.
- More dangerous combinations of support and elite enemies.
- Increased enemy durability where appropriate.
- More meaningful encounter mechanics.
- Additional environmental threats.

Enemy difficulty should come from how encounters function, not exclusively from inflated statistics.

The Deflect enchantment should not become a blunt solution to excessive ranged damage. Ranged combat needs to be balanced through its own systems.

## 4. Movement and Stamina

The existing rolling system could be replaced with a stamina-based movement system.

Proposed mechanics:

- Sprinting becomes available.
- Players can perform multiple consecutive rolls.
- Sprinting continuously consumes stamina.
- Rolling consumes a larger amount of stamina immediately.
- Repeated rolls become increasingly costly.
- Exhaustion temporarily prevents sprinting and rolling.
- Normal walking and combat remain available during exhaustion.

Stamina should create movement decisions without making ordinary movement unnecessarily restrictive.

It could also interact with environmental conditions:

- Heat increases stamina consumption.
- Cold reduces stamina regeneration.
- Equipment and character progression can improve stamina management.

The exact exhaustion behavior and resource costs remain undecided.

## 5. Armor Equipment Slots

The current armor system could be divided into three separate equipment slots:

1. Helmet
2. Chestplate
3. Boots

The intended specialization would be:

| Slot | Primary purpose |
|---|---|
| Helmet | Utility, ranged combat, artifacts and support |
| Chestplate | Defense, health and damage resistance |
| Boots | Mobility, stamina and evasion |

This would provide more opportunities for equipment combinations and character specialization.

There is an indication that the game's underlying arrays may permit additional equipment slots, potentially up to approximately 255 entries. This is not yet a verified implementation capability.

The actual work may involve:

- Equipment enumeration and registration.
- Inventory handling.
- Serialization and persistence.
- Equipment UI.
- Drop generation.
- Enchantment eligibility.
- Multiplayer synchronization.

### 5.1 Armor enchantment slots

A major concern is accidentally tripling the number of available armor enchantments when splitting armor into three pieces.

The proposed solution is to give each armor piece one enchantment slot, preserving three selected armor enchantments across the character.

Two possible implementations remain under consideration:

- Each slot offers nine choices, providing greater player selection.
- Each slot offers three choices, retaining the original game's selection structure.

The nine-choice approach becomes particularly attractive if deterministic lapis-based enchantment acquisition is implemented.

Special restrictions should remain character-wide where appropriate. For example, Final Shout should not become stackable simply because it can now appear on multiple armor pieces.

Gilded equipment also needs consideration because it provides an additional enchantment. Its contribution to the overall enchantment budget has not been finalized.

### 5.2 Enchantment effectiveness

An initial idea was to reduce enchantment effectiveness to one-third of its current value.

However, this introduces difficulties for effects that do not operate through simple numerical bonuses. Final Shout, cooldowns and trigger-based effects cannot necessarily be scaled using a universal multiplier.

The more recent direction is to control enchantment availability through the equipment-slot redesign rather than relying on a universal effectiveness reduction.

### 5.3 Protection and damage reduction

Protection currently exhibits logarithmic or diminishing behavior when damage reduction effects are combined.

This needs investigation and correction.

The actual damage calculation and stacking behavior should be understood before changing the system. The objective is to make damage reduction predictable and useful without allowing excessive stacking.

## 6. Mining, Resources and Economy

A mining system would provide additional reasons to explore missions and collect resources.

Potential mechanics:

- Resource deposits distributed throughout maps.
- Mining deposits to obtain crafting materials.
- Selling resources for emeralds.
- Trading with NPCs.
- Crafting specific equipment.
- NPC contracts that request particular materials.

The system should reward exploration without turning missions into repetitive resource-collection chores.

### 6.1 Currency roles

The proposed currency structure is:

| Currency | Intended purpose |
|---|---|
| Emeralds | General purchases, trading and NPC transactions |
| Lapis | Applying specific enchantments |
| Materials | Crafting and equipment upgrades |
| Rubies | Character skills and instant Blacksmith upgrade completion |
| Diamonds | Special weaponry and rare progression |

The intention is to give each currency a distinct purpose.

### 6.2 Lapis and enchantments

Lapis could replace the existing enchantment reroll system.

Instead of repeatedly rerolling equipment and hoping for a particular enchantment, players could spend a substantially higher amount of lapis to apply a specific enchantment.

This would make equipment progression more predictable and allow players to work toward specific builds.

The exact costs and restrictions remain undecided.

### 6.3 Rubies

Rubies would replace diamonds in the proposed skill and Blacksmith systems.

Rubies would have two primary uses:

- Purchasing character skills.
- Instantly completing Blacksmith upgrades.

The Blacksmith upgrade shortcut would cost exactly one ruby, regardless of the upgrade's current level or remaining requirements.

This does not replace the normal Blacksmith progression system. Players who do not want to spend rubies can continue using the existing upgrade process.

The intention is to preserve the Blacksmith's normal progression loop while providing an alternative for players who have a particular piece of equipment they want to finish immediately.

Diamonds would consequently remain available for other rare progression systems and special equipment.

## 7. Character Skill Tree

A relatively compact skill tree would provide additional character progression.

The early progression could focus on straightforward improvements, while later unlocks introduce more substantial effects and mechanics.

Potential categories:

- Health.
- Stamina capacity and regeneration.
- Melee damage.
- Ranged damage.
- Movement speed.
- Ammunition efficiency.
- Healing.
- Environmental resistance.
- Elite damage.
- Artifact cooldowns.
- Character-wide enchantments.

### 7.1 Character-wide enchantments

Some later skill unlocks could provide enchantment-like effects directly to the character.

These would be separate from equipment enchantments.

The character-wide effects would need their own progression and data handling, then be incorporated into the player's effective capabilities.

Care must be taken to prevent unintended stacking when the same enchantment exists on both equipment and the character.

### 7.2 Skill tree philosophy

The skill tree should avoid becoming a large collection of mandatory incremental stat increases.

The goal is to create meaningful build decisions and unlock new interactions.

The design should avoid becoming what was jokingly described as **PathOfSpreadsheets**: dozens of small statistical improvements that players purchase simply because they are available.

## 8. Environmental Conditions

Maps could introduce temperature and environmental hazards.

Potential conditions:

| Condition | Effect |
|---|---|
| Extreme heat | Periodic damage |
| Extreme cold | Reduced movement speed |
| Comfortable conditions | No penalty |

Players could mitigate environmental conditions through:

- Protective equipment.
- Consumables.
- Shelter.
- Alternative routes.

Environmental conditions could also interact with stamina:

- Heat increases stamina consumption.
- Cold reduces stamina regeneration.

These systems should be telegraphed and manageable. Environmental hazards should create interesting decisions rather than constant background annoyance.

## 9. Quests and Targeted Progression

A quest system would provide additional progression paths and rewards.

Potential quest categories:

- Exploration.
- Combat.
- Resource collection.
- Weapon-family challenges.
- Boss hunting.
- NPC contracts.

Potential rewards:

- Specific weapons.
- Rare materials.
- Common materials.
- Emeralds.
- Other progression resources.

The primary purpose is to give players a way to work toward specific equipment and resources without completely eliminating random equipment drops.

NPC contracts could also provide repeatable objectives and create ongoing demand for materials.

## 10. Season Pass

The overhaul could customize the rewards available through the free season pass or potentially implement its own reward track.

Possible rewards include:

- Custom weapons.
- Armor.
- Rare and common materials.
- Emeralds.
- Lapis.
- Rubies.
- Consumables.
- Cosmetics.
- Special modification materials.

A significant technical question is how much of the existing season-pass system is server-authoritative.

Ideally, progression, eligibility, claim validation and reward grants should be controlled by the authoritative system rather than relying on client-side state.

The client would still need to display reward definitions and progression information.

## 11. Daily Trials Overhaul

Daily Trials should become a more substantial repeatable challenge system.

Potential improvements:

- More consequential mission modifiers.
- Better combinations of enemy types and abilities.
- Higher difficulty tiers.
- More specialized challenges.
- Improved and expanded rewards.
- Additional reasons to experiment with different equipment.

Challenge categories could include:

- Melee-focused challenges.
- Ranged-focused challenges.
- Limited healing.
- Environmental hazards.
- Elite hunting.
- Other equipment or combat restrictions.

Rewards could include materials, emeralds, lapis, rubies, rare crafting components and exclusive equipment.

The reward structure should encourage experimentation instead of reinforcing the same dominant builds.

## 12. New Endgame Content

The original game's endgame needs substantially more content and progression.

Three related concepts are being considered.

### 12.1 Gated endgame unlock

A new mode could unlock after completing a significant progression requirement.

Potential unlock conditions:

- Completing the campaign at Apocalypse +10.
- Reaching character level 150.

The preferred direction is to make the unlock represent an actual gameplay accomplishment rather than relying exclusively on character level.

Level 150 could potentially serve as an alternate unlock condition.

### 12.2 Endless Mode

An endless mode would provide a repeatable challenge for players who have completed the campaign.

Potential structure:

1. Enter an arena or dungeon.
2. Clear increasingly difficult encounters.
3. Periodically fight elite groups, minibosses or bosses.
4. Receive limited opportunities to recover or adjust equipment.
5. Continue until defeated or the player chooses to leave.

Difficulty could increase through:

- More dangerous enemy compositions.
- Increasing numbers of elite enemies.
- Additional enemy abilities and combinations.
- Environmental hazards.
- Periodic boss encounters.

Rewards would scale with progress, with special rewards at particular milestones.

The objective is to test builds and provide a long-term challenge, not simply increase enemy health indefinitely.

### 12.3 A new dimension

A more ambitious idea is to introduce an entirely separate dimension as a major endgame environment.

Rather than selecting another mission from the map, the player could be physically pulled out of the current world and transported somewhere unfamiliar.

The transition itself could be part of the experience.

Potential direction:

- An unusual event occurs during a mission.
- The environment begins behaving incorrectly.
- Something forcibly removes the player from the current dimension.
- The player arrives somewhere completely unfamiliar.
- The objective becomes surviving, exploring and potentially finding a way back.

Possible environmental concepts include:

**The Void**
- Unstable terrain.
- Unusual gravity.
- Floating islands.
- Areas that shift or disappear.
- Rare materials unavailable elsewhere.

**The Inverted World**
- Familiar environments distorted into hostile versions.
- Existing enemies with altered abilities.
- Unique equipment modifications.
- Exploration and environmental puzzles.

**The Beyond**
- Unfamiliar architecture.
- New enemy factions.
- Unique bosses.
- Progressively deeper regions with increasing danger.

These are thematic possibilities rather than finalized settings.

The dimension could have its own progression, enemies, resources, equipment and environmental mechanics.

Endless Mode could potentially exist as an activity within this dimension.

### 12.4 Endgame structure

The three systems could serve different purposes:

| System | Primary purpose |
|---|---|
| Daily Trials | Repeatable challenges and targeted rewards |
| Endless Mode | Long-term difficulty and build testing |
| New Dimension | New exploration, enemies, equipment and progression |

The new dimension is currently the most ambitious concept and could serve as the major endgame expansion.

Apocalypse +10 would be an unlock requirement, not necessarily the ultimate difficulty ceiling of the overhaul.


### 12.5 True End Finale: The Ender Dragon Encounter

To give the Echoing Void arc a definitive endgame conclusion, the Vengeful Heart of Ender encounter could serve as a narrative fake-out that transitions directly into a multi-stage boss fight against the Ender Dragon.
In this framing, the Ender Dragon is established as the true architect behind the Orb of Dominance, aligning with the original game's "Free the End" theme and recontextualizing the Heart of Ender as a subordinate manifestation of its power.
The encounter would unfold across three escalating phases:

Phase 1: Siege and Aerial Bombardment

The initial phase focuses on dismantling the dragon's environmental defenses while managing wide-area aerial suppression.
• End Pillar destruction: Players must destroy the surrounding End Pillars to make the dragon vulnerable, giving melee-focused builds clear ground objectives while ranged builds apply pressure.
• Carpet-bombing runs: Rather than firing isolated projectiles, the dragon executes sweeping passes across the arena, dropping multi-projectile rows of fireballs that force continuous movement.

Phase 2: Arena Destruction and Void Fire

Once the pillars are destroyed, the encounter shifts toward dynamic terrain loss and aggressive area denial.
• Procedural terrain destruction: The dragon physically obliterates sections of the End island where players are standing, progressively shrinking the playable space.
• Void Fire strafing: The dragon performs low-altitude passes while breathing Void Fire, a high-damage hazard that restricts safe positioning across the remaining terrain.

Phase 3: The Orb of Absolute Power

At the start of the final phase, the dragon emits a roar and pulls the shattered fragments of the defeated Heart of Ender together into the Orb of Absolute Power, embedding it directly into its chest.
This phase introduces high-intensity bullet-hell patterns alongside spatial and temporal mechanics:
• Physical clones: The Orb generates solid, active copies of the dragon that move and attack independently rather than vanishing on contact like Illusioner decoys.
• Z-axis and aerial threats: Attacks utilize verticality and mid-air spaces rather than remaining confined to the ground plane.
• Void Bursts and temporal rewind: The dragon fires localized, high-energy Void Bursts at positions players previously occupied, then rewinds the arena state—snapping players back into mid-air over destroyed terrain and requiring rapid Elytra deployment to recover.
• Recursive shard depletion: Rather than relying on a single oversized health pool, the dragon's health bar is divided into sub-stages. Depleting a sub-stage ejects one of the Orb's constituent shards completely drained of its elemental power, permanently stripping away a portion of the dragon's maximum health and escalating the encounter's intensity.

---

## 13. Modding and Development Toolkit

Beyond the gameplay overhaul, there is a longer-term ambition to create a community Minecraft Dungeons development kit.

The intention is to make it possible for other people to create and distribute their own modifications, including potentially continuing development if the original project is abandoned.

Potential toolkit components:

### Map editing
- Proper map editing functionality.
- Support for creating entirely new maps.
- Tools that allow other developers to contribute new environments.

### Runtime modding
- Runtime extension through UE4SS and Lua where practical.
- A more accessible alternative to relying entirely on opaque .pak workflows.
- Support for adding and modifying game functionality.

### Development support
- Game-specific autocomplete.
- Verified examples from Minecraft Dungeons scripts.
- SDK dumps and reflection data.
- Confidence and provenance information for generated documentation.

### Mod distribution
- Standardized mod packaging.
- Dependency management.
- Loading and compatibility handling.
- A consistent development workflow.

A runtime extension has already demonstrated the potential to add equipment slots to the game's existing six-slot system in under 200 lines of code. However, native registration and the final implementation remain unresolved.

The longer-term objective is to make the game's underlying systems accessible enough that other developers can build substantial content without having to independently reverse-engineer everything.

---

## 14. Technical Investigation and Implementation Considerations

The overhaul will require more than changing item statistics and configuration values.

Several systems may need direct modification or runtime extension.

Important areas to investigate:

- Procedural arena destruction and dynamic navigation-mesh updates during active boss encounters.
- State-history recording and entity-position rollback for temporal rewind mechanics.
- Multi-stage boss health-bar segmentation and sub-phase transitions.
- Equipment registration and inventory structures.
- Equipment serialization and persistence.
- Enchantment assignment and restrictions.
- Player stat calculation and stacking.
- Damage reduction calculations.
- Stamina and movement behavior.
- Ranged weapon and quiver interactions.
- Resource drops and NPC trading.
- Quest progression and reward handling.
- Season-pass progression and claim validation.
- Multiplayer synchronization.
- Map creation and loading.
- Mod loading and compatibility.

The game's existing architecture should be investigated before committing to specific implementation approaches.

In particular, apparent capacity in an array or data structure does not necessarily mean that every system using it supports additional entries.

Technical feasibility, verified behavior and design intent should remain separate throughout development.

---

## 15. Overall Design Principles

The project currently follows several broad principles:

1. **Improve viability before resorting to nerfs.** Underperforming equipment should receive attention before dominant equipment is indiscriminately weakened.

2. **Mechanics over arbitrary statistics.** Difficulty should come from encounter design, enemy behavior and meaningful mechanics.

3. **Progression should offer player control.** Players should have ways to pursue specific equipment and upgrades rather than depending entirely on random drops.

4. **Currencies should have distinct purposes.** Avoid introducing resources that overlap unnecessarily.

5. **Preserve the game's accessibility.** Additional depth should not require an excessive amount of micromanagement.

6. **Avoid unnecessary complexity.** Systems should create decisions, not simply more numbers to manage.

7. **Preserve existing equipment identities.** Rebalancing should not erase what makes individual weapons interesting.

8. **Make endgame progression substantial.** Completing the original campaign should be the beginning of additional content, not the end of meaningful progression.

9. **Build toward community modding.** The longer-term toolkit should make the game's systems more accessible to other developers.

---

## 16. Outstanding Decisions

The following areas still require design decisions or technical investigation:

- Telegraphing clarity and reaction windows for temporal rewind and mid-air Elytra recovery.
- Whether ejected, power-drained Orb shards act solely as max-HP thresholds or remain in the arena as physical obstacles.
- Exact weapon balance targets and the list of weapons requiring adjustments.
- Final ranged weapon roles and quiver mechanics.
- Stamina costs, regeneration and exhaustion behavior.
- Whether armor enchantment slots offer three or nine choices.
- How gilded enchantments interact with the new enchantment budget.
- The precise Protection damage-reduction calculation.
- Lapis costs and restrictions for deterministic enchantment application.
- Ruby availability and skill-tree costs.
- Diamond-based special equipment progression.
- Mining resource distribution and crafting recipes.
- Environmental hazard severity and mitigation.
- Quest structure and repeatable contracts.
- Season-pass implementation and authority.
- Daily Trial difficulty and reward structure.
- Endless Mode unlock conditions and scaling.
- The identity and structure of the new dimension.
- Technical requirements for expanding equipment slots and supporting new maps.

## Conclusion

The overhaul is intended to address the original game's limitations as a connected set of systems rather than a collection of isolated balance changes.

Weapon viability, ranged combat, armor specialization, enchantments, stamina, mining, currencies, quests and environmental conditions should reinforce one another.

The progression systems should give players greater control over their builds, while the difficulty and endgame systems provide reasons to keep developing those builds.

The longer-term ambition extends beyond the overhaul itself: a community development toolkit that makes Minecraft Dungeons substantially more accessible to modders and content creators.