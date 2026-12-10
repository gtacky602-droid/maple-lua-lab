"""Prepare a recommended-level replay using the existing P2 equipment and admission APIs."""
def prepare(bench, session, case, spec, mode, seed, party):
    ctx=bench.SESSIONS[session]; s,core,lua=ctx["state"],ctx["core"],ctx["lua"]
    core.action(s,"story_start")
    core.grantExp(s,bench.LEVELS[case["level"]-1]["maple_reference_total_exp_to_reach"],"quest")
    assert s.progression.level==case["level"]
    s.mora=5_000_000
    ally=case["ally"]
    for quest in [case["starterQuest"],case["weaponQuest"]]:
        s.story.quests[quest]=lua.table_from({"status":"complete","count":4,"cycles":1})
    core.action(s,"story_select_joined:"+case["starterQuest"])
    assert (s.companion or "amber")==ally
    core.action(s,"weapon_equip:traveler:"+case["weapon"])
    assert core.equippedWeapon(s,"traveler")==case["weapon"]
    ally_weapon=core.equippedWeapon(s,ally)
    assert ally_weapon==case["allyWeapon"]
    for weapon,upgrade in [(case["weapon"],case["upgrades"]),(ally_weapon,case["allyUpgrades"])]:
        for _ in range(upgrade): core.action(s,"weapon_upgrade:"+weapon)
        assert (s.weapons.upgrades[weapon] or 0)==upgrade
    bench.equip(s,core,lua,1,case["heroItems"])
    bench.equip(s,core,lua,2,case["allyItems"])
    for actor in (s.actors[1],s.actors[2]): actor.hp=actor.maxhp
    core.enterStoryNode(s,spec["hub"])
    core.action(s,"story_accept:"+spec["challenge"]+"-commission")
    core.enterStoryNode(s,spec["node"])
    core.action(s,f"stygian_start:{case['boss']}:{mode}:troupe")
    run=s.endgameRun
    assert run.match==case["boss"] and run.rules.id==mode and run.rules.level==case["level"] and run.set=="troupe"
    assert run.rules.limit==case["limit"]
    stats=[[s.actors[i].atk,s.actors[i].maxhp] for i in (1,2)]
    assert [*stats,run.boss.hp]==case["expected"]["p2"],(stats,run.boss.hp,case)
    if party=="solo":s.actors[2].hp=0
    s.inventory.combatRng=seed
    return dict(level=s.progression.level,mode=run.rules.id,node=s.story.node,companion=ally,weapon=case["weapon"],
                allyWeapon=ally_weapon,actors=stats,bossHp=run.boss.hp,entity=run.boss.id,
                set=run.set,limit=run.rules.limit,artifacts=bench.native(s.inventory["items"]))
