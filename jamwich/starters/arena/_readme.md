The jam starts as a working top-down survivors arena. Build on it.

- **Genre:** single-player, top-down 2D arena survival on an endless meadow. You move and dash; weapons fire themselves.
- **Run:** pick a hero and survive ten one-minute waves in five phases, from a sunny picnic to a brass dawn. Reaching a phase heals 35% of max HP and brings tougher enemies, some of them "fancy" (they found a hat). Bosses arrive in waves 4, 8 and 10. You win when time is up and no boss is left.
- **Growth:** kills drop XP gems. Each level-up pauses and offers 3 random weapons or relics; picking an owned weapon levels it up. At weapon levels 3 and 6 you also pick 1 of 3 bonuses.
- **Controls:** WASD or arrow keys move, Space or Shift dashes, the mouse picks cards. On a phone: drag in the lower left to move, tap DASH, tap cards.
- **Tone and look:** silly, friendly and readable. 16x16 pixel art from Ninja Adventure (CC0, `assets/ninja_adventure/`).
- **Code:** the game is in `core/`; its own content is `core/content/base_content.gd` and the waves `core/content/waves.gd`.

### What slices can register

Call `registry.call("add", kind, id, fields)`. State every number listed; the caps are in `jamwich.toml`.
`@@SLICES@@/starter/pizza_chef/` shows each of these, with a custom weapon.

| Kind | Numbers | Other fields |
| --- | --- | --- |
| `hero` | `max_hp`, `speed`, `pickup_radius` | `display_name`, `description`, `starting_weapon` (weapon id), `color_hex`, `hat_style` (`crown`, `beanie`, `antenna`), `sprite_id` |
| `weapon` | `damage`, `cooldown`, `projectile_speed`, `projectile_count`, `spread_deg`, `pierce`, `range_px` | `display_name`, `description`, `color_hex`, `attack_kind` (`projectile`, `nova`, `custom`), `behavior_script_path`, `sprite_id`, `icon_id` |
| `relic` | `stat_modifiers`: `damage_mult`, `speed_mult`, `cooldown_mult`, `max_hp`, `heal`, `pickup_radius` | `display_name`, `description`, `color_hex`, `icon_id` |
| `enemy` | `max_hp`, `speed`, `contact_damage`, `xp_value`, `radius` | `display_name`, `color_hex`, `shape` (`circle`, `diamond`, `hex`, `square`), `sprite_id` |
| `boss` | the same as `enemy`, with higher caps | the same as `enemy` |

A new enemy roams into any wave. A new boss can show up in waves 6 and 9. Sprite and icon ids are listed in `core/visuals/sprite_catalog.gd`; without one a flat shape is drawn.

**Custom weapons:** set `attack_kind` to `custom` and `behavior_script_path` to a script in your slice folder that extends `ArenaWeaponBehavior` and overrides `fire(arena, player, def, damage)`. It should do no more than the weapon's registered numbers say.

**Events** for `on_event(event, payload)`:

| Event | Payload |
| --- | --- |
| `run_start` | `hero_id` |
| `wave_start` | `wave` (from 1), `phase`, `boss_id` ("" when none) |
| `enemy_killed` | `enemy_id`, `is_boss`, `fancy` |
| `level_up` | `level` |
| `run_end` | `victory`, `wave`, `level`, `kills`, `elapsed_s` |
