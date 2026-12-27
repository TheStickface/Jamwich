class_name ArenaUpgradeDraft
extends RefCounted
## The cards offered on a level-up: weapons and relics, drawn at random.

const OWNED_WEAPON_TICKETS := 2  # owned weapons are twice as likely to show up, so bonuses are reachable


static func build_choices(player: ArenaPlayer, count: int) -> Array[Dictionary]:
	var pool: Array[Dictionary] = []
	for wid: String in ArenaContent.get_sorted_weapon_ids():
		var w := ArenaContent.get_weapon(wid)
		if w != null:
			var cur_lvl := int(player.get_weapon_slot(wid).get("level", 0)) if is_instance_valid(player) else 0
			var label := "LVL %d" % (cur_lvl + 1) if cur_lvl > 0 else "NEW WEAPON"
			if ArenaWeaponMastery.is_bonus_level(cur_lvl + 1):
				label += " + BONUS"
			var card := {
				"kind": "weapon",
				"id": w.id,
				"title": w.display_name,
				"tag": label,
				"author": w.author,
				"description": w.description,
				"color_hex": w.color_hex,
				"icon_id": w.icon_id,
			}
			for _t: int in range(OWNED_WEAPON_TICKETS if cur_lvl > 0 else 1):
				pool.append(card)
	for rid: String in ArenaContent.get_sorted_relic_ids():
		var r := ArenaContent.get_relic(rid)
		if r != null:
			pool.append({
				"kind": "relic",
				"id": r.id,
				"title": r.display_name,
				"tag": "RELIC",
				"author": r.author,
				"description": r.description,
				"color_hex": r.color_hex,
				"icon_id": r.icon_id,
			})
	pool.shuffle()
	var out: Array[Dictionary] = []
	for card: Dictionary in pool:
		if out.size() < count and not out.has(card):
			out.append(card)
	return out
