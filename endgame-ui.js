import {initArtifactDomainUI} from './artifact-domain-ui.js';

export function dvalinCrystalText(view){
 const crystal=view.crystal;
 if(crystal?.remaining||crystal?.opensIn){
  const position=crystal.onStep===undefined?view.label:
   crystal.onStep?(crystal.remaining?'首の結晶を攻撃（J）':'踏み場で待機'):
   crystal.direction?`${crystal.direction==='left'?'左':'右'}へ移動して結晶の下へ`:'踏み場へジャンプ';
  const ticks=crystal.remaining??crystal.opensIn;
  const time=(Math.ceil(ticks/6)/10).toFixed(1);
  return `${position} ｜ ${crystal.remaining?'残り':'結晶が開くまで'}${time}秒`;
 }
 if(view.stage==='takeoff'&&crystal?.damage!==undefined){
  return crystal.damage>0?`結晶に${crystal.damage}ダメージ ｜ 踏み場が降下`:'結晶が閉じた ｜ 次の体勢崩しへ';
 }
 return '';
}

export function knaveContractText(view){
 return view.actors.map(a=>`${a.id===1?'旅人':'同行'} 契約 ${a.debt} / ${a.cap}${a.feather?' ◇ 羽印':''}`).join(' ｜ ');
}

function knaveLampText(view,selected){
 if(!selected.debt)return '';
 const cue=view.lampCue;
 if(!cue)return '回復するか、両端の返済灯へ';
 const lamp=cue.index===1?'左の返済灯':'右の返済灯';
 const destination=cue.needsGround?`床へ降りて${lamp}へ`:view.nearLamp?lamp:`${lamp}へ`;
 return `${destination} ｜ 完済まであと${cue.payments}回`;
}

export function knaveFeastText(view){
 const seconds=ticks=>(Math.ceil(ticks/6)/10).toFixed(1);
 if(view.transformTicks)return `凶月の羽化 ｜ 戦闘再開まで${seconds(view.transformTicks)}秒`;
 const result=view.feastResult;
 if(result?.kind==='interrupted'){
  const owner=result.actor===1?'旅人':result.actor===2?'同行キャラ':'味方';
  return owner+'が羽印で赤宴を中断'+(view.exposure?` ｜ 反撃できる時間 ${seconds(view.exposure)}秒`:'');
 }
 const selected=view.actors[view.active-1];
 const interrupt=view.window&&selected.feather&&('償還の一撃（H）で中断'+
  (view.interruptTicks?`・残り${seconds(view.interruptTicks)}秒`:''));
 if(result?.kind==='ended')return ['前方奔流が収まった',interrupt].filter(Boolean).join(' ｜ ');
 const hint=interrupt||(view.airborne?'高空。地面の赤い予告から離れる':knaveLampText(view,selected));
 return [view.title,hint].filter(Boolean).join(' ｜ ');
}

export function shoukiTrialText(view){
 const result=view.trialResult;
 if(result?.kind==='core-hit'){
  return '端末弾が胸部に命中'+(view.exposure?` ｜ 攻撃できる時間 残り${Math.ceil(view.exposure/60)}秒`:'');
 }
 if(view.trialTime!==undefined){
  const aim=view.aim;
  let action;
  if(view.trialSpawning)action='滅度機の出現を待つ';
  else if(view.trialLeft>0)action=`滅度機を攻撃（J） ｜ 残り${view.trialLeft}基`;
  else if(aim?.fired)action='端末弾が飛行中';
  else if(aim?.confirmed)action='端末を発射準備中';
  else if(aim&&!aim.mine)action='味方が端末を照準中';
  else if(aim?.canConfirm===false)action='射撃受付終了 ｜ Escで照準を中止';
  else if(aim)action=aim.target==='core'?'胸部へ射撃を確定（H）':'照準を胸部に戻す';
  else action=view.canAim?'端末を構える（H）':'端末の発射受付終了';
  return `${action} ｜ 残り${(Math.ceil(view.trialTime/6)/10).toFixed(1)}秒`;
 }
 if(result){
  if(result.resumed)return '装甲0で戦闘再開 ｜ 足元から本体を攻撃';
  if(result.damage===undefined)return '時間切れ。刹那生滅が来る';
  return result.damage?`刹那生滅が命中・${result.damage}ダメージ`:'刹那生滅の被ダメージなし';
 }
 return '';
}

export function signoraSealStrikeText(strike){
 if(!strike)return '';
 const source={moth:'紅蓮蛾の一撃',pyro:'炎の一撃',plain:'繭への一撃'}[strike.source];
 return `${source}で${strike.damage}削った`+(strike.remaining===0?' ｜ 氷の繭が割れた':'');
}

export function signoraReleaseText(release,device){
 if(!release)return '';
 const side=release.side===1?'左':'右';
 const floor=device==='霜眼'?'火床':'氷床';
 return `${side}の${device}を放出`+(release.floors?` ｜ 近くの${floor}を${release.floors}か所消した`:'');
}

export function apepDomeText(view){
 const pulse=view.finalPulse;
 const result=pulse&&(pulse.protected?'ドームで最後の余波を防いだ':
  pulse.damage>0?`最後の余波が命中・${pulse.damage}ダメージ`:'最後の余波の被ダメージなし');
 if(view.exposure)return [result,`攻撃の好機 ｜ 残り${Math.ceil(view.exposure/60)}秒`].filter(Boolean).join(' ｜ ');
 if(result)return result;
 if(!view.domes?.length)return '';
 const position=view.domeCue&&['左','中央','右'][view.domeCue.index-1];
 const dome=position?`${position}のドーム`:'ドーム';
 let action;
 if(!view.domes[0].open)action='ドームが開くまで待つ';
 else if(view.protected)action=`${dome}の内側`;
 else if(view.domeCue?.needsGround)action=`床に降りて${dome}へ`;
 else action=`${dome}の内側へ`;
 const pulseLabel=view.nextPulseFinal?'最後の余波':'次の余波';
 return action+(view.nextPulse?` ｜ ${pulseLabel}まで${(Math.ceil(view.nextPulse/6)/10).toFixed(1)}秒`:'');
}

export function childeDropText(drop,cleanseSide){
 const outcome=drop.cleansed==='after'?'断流解除済み。落撃地点は固定':'追雷の落下地点が固定';
 let status;
 if(drop.phase==='cancelled')status=drop.cleansed==='before'?'固定前に断流を解除。追雷中止':'追雷中止';
 else if(drop.phase==='tracking'){
  const lamp=cleanseSide==='left'?'左の金灯':cleanseSide==='right'?'右の金灯':'金灯';
  const time=drop.lockIn?` ｜ 固定まで${(Math.ceil(drop.lockIn/6)/10).toFixed(1)}秒`:'';
  status=drop.targeted?`追尾中。${lamp}で追雷を止める${time}`:'味方を追尾中。落撃の予告から離れる';
 }
 else if(drop.phase==='locked')status=outcome+'。予告位置から離れる';
 else if(drop.damage===undefined)status='固定地点に落撃';
 else status=drop.damage>0?`落撃が命中・${drop.damage}ダメージ`:'落撃の被ダメージなし';
 return status+(drop.recovery?` ｜ 反撃の隙 ${(drop.recovery/60).toFixed(1)}秒`:'');
}

const raidenSlashResults={protected:'花蕊で大太刀を防いだ',hit:'大太刀が命中',unharmed:'大太刀の被ダメージなし'};
const raidenDomeDirections={left:'左の保護域へ',right:'右の保護域へ',ground:'床へ降りて保護域に入る'};

export function raidenFlowerText(flower,move){
 if(flower.slashResult)return raidenSlashResults[flower.slashResult];
 const countdown=flower.slashIn?` ｜ 大太刀まで${(Math.ceil(flower.slashIn/6)/10).toFixed(1)}秒`:'';
 if(flower.protected){
  const status=flower.inside?'保護域内 ｜ 大太刀を防げる':`保護域外 ｜ ${raidenDomeDirections[flower.approach]??'円の内側へ'}`;
  return status+countdown;
 }
 if(move==='WR15')return '保護域なし ｜ 大太刀に備える'+countdown;
 if(flower.ready)return `通常攻撃で充填 ${flower.value} / ${flower.max} ｜ 残り${Math.ceil(flower.limit/60)}秒`;
 return flower.limit?'花蕊が現れるまで待つ':'充填受付終了';
}

const narwhalForms={WV12:'獣の突進','WV12.vishap':'竜の跳躍','WV12.jellyfish':'クラゲの水弾'};

export function narwhalObjectText(object){
 const hits=object.max-object.hp;
 if(object.kind==='kernel'){
  const remaining=(Math.ceil(object.time/6)/10).toFixed(1);
  return `幻形の核 ｜ 通常攻撃をあと${object.hp}回 ｜ 残り${remaining}秒`;
 }
 if(!object.time)return '渦の眼の爆発範囲から離れる';
 return `渦の眼　命中 ${hits} / ${object.max}回 ｜ 残り${Math.ceil(object.time/60)}秒`;
}

export function narwhalJourneyText(journey,stage){
 const v=journey;
 if(v.kernelStagger)return `核を中断 ｜ 幻影に${v.kernelStagger.loss}ダメージ・残り${Math.ceil(v.kernelStagger.ticks/60)}秒`;
 if(v.incoming)return `核の受付終了 ｜ ${narwhalForms[v.incoming]}`;
 if(v.exposure)return `反撃できる時間 残り${Math.ceil(v.exposure/60)}秒`;
 if(v.exposureOpensIn){
  const returned=v.returnLoss===undefined?'星海に到着':`鯨に${v.returnLoss}ダメージ`;
  return `${returned} ｜ 反撃まで${Math.ceil(v.exposureOpensIn/60)}秒`;
 }
 if(v.transitionTicks){
  const destination=stage==='expel'?'星海に戻るまで':v.scene==='inner'?'腹中で動けるまで':'腹中に入るまで';
  return `${destination}${Math.ceil(v.transitionTicks/60)}秒`;
 }
 if(stage==='weak')return '反撃終了';
 if(v.returnLoss!==undefined)return `星海へ帰還 ｜ 鯨に${v.returnLoss}ダメージ`;
 if(stage==='swallow')return '腹中へ移動中';
 if(stage==='expel')return '星海へ帰還中';
 if(v.scene==='inner')return '幻影を倒すと星海へ帰還';
 if(v.low)return '鯨が衰弱。以後は星海で戦う';
 return v.queued?'現在の技の後に腹中へ':'';
}

const primalObjectNames={gate:'障壁',bud:'芽',pillar:'柱'};
const primalPillars=['左の柱','中央の柱','右の柱'];
const primalTrialNames={WG05:'障壁',WG06:'擬態芽',WG14:'柱',WG16:'障壁'};

export function primalTrialText(primal){
 const {cuts,objects,closing,tick,trial,exposure,exposureOpensIn,cutAt,cutCue,largeOrbWarning}=primal;
 const seconds=ticks=>(Math.max(0,Math.ceil(ticks/6))/10).toFixed(1);
 const parts=[`足場 ${10-cuts}/10`];
 const targets=Array.isArray(objects)?objects:[];
 if(targets.length){
  const durability=targets.map((o,i)=>{
   const name=o.kind==='pillar'?primalPillars[i]:primalObjectNames[o.kind]+(targets.length>1?i+1:'');
   return `${name} ${o.units}/${o.max}`;
  });
  parts.push(...durability,`受付終了まで${seconds(closing-tick)}秒`);
 }else{
  const name=primalTrialNames[trial?.card];
  if(trial?.outcome==='expired')parts.push(`${name}の受付終了`);
  if(trial?.outcome==='broken'&&(exposureOpensIn||exposure))parts.push(`${name}を破壊`);
  if(exposureOpensIn)parts.push(`反撃開始まで${seconds(exposureOpensIn)}秒`);
  else if(exposure)parts.push(`反撃できる時間 ${seconds(exposure)}秒`);
  else if(trial?.outcome==='broken')parts.push('反撃終了');
 }
 if(largeOrbWarning)parts.push('大玉に注意');
 if(cutCue)parts.push(cutCue.needsMove?'白線より右へ':'白線の右側を維持',`床切断まで${seconds(cutCue.remaining)}秒`);
 else if(cutAt&&tick<cutAt)parts.push('左端が崩れます。白線より右へ');
 return parts.join(' ｜ ');
}

export function falseMoonEncounterText(v){
 const seconds=ticks=>(Math.max(0,Math.ceil(ticks/6))/10).toFixed(1);
 const votes=v.vote?` ｜ 同意 ${v.vote.count} / ${v.vote.required}`:'';
 const r=v.rule;
 if(r){
  const law=r.kind==='away'?`博士に背を向ける（${r.away==='left'?'左':'右'}向き）`:'移動・回避・ジャンプを止める';
  if(v.tick<420)return `${r.state==='rule'?'判定中':'準備'} ｜ ${law} ｜ ${Math.ceil(r.remaining/60)}秒${r.violated?' ｜ 違反':''}`;
  return r.violated?'判定終了 ｜ 罰の予告から離れる':'禁令をクリア';
 }
 if(v.card==='WM08'){
  if(v.wardResult){
   if(v.wardResult.protected)return '柱で衝撃を防いだ';
   return v.wardResult.damage?`衝撃が命中 ｜ ${v.wardResult.damage}ダメージ`:'衝撃の被ダメージなし';
  }
  const cue=v.wardCue;
  if(!cue)return v.cover?'保護範囲の内側':'柱の青い枠の中へ';
  const side=['左','中央','右'][cue.index-1];
  const position=cue.inPosition?'青い枠の内側で待機':`${cue.needsGround?'床へ降りて':''}${side}の柱の青い枠へ`;
  return `${position} ｜ 衝撃まで${seconds(cue.remaining)}秒`;
 }
 if(v.confirm)return `異界へ移るまで ${seconds(v.confirm)}秒${votes}`;
 if(v.card==='WM13'){
  if(v.riftRemaining===undefined)return '盤面中央に裂け目が開く';
  if(!v.riftRemaining)return '裂け目の受付終了';
  const entry=v.vote?.mine?'入場に同意済み':v.canUse?'Hで異界への入場を確認':
   v.riftNeedsDescend?'床へ降りて中央の裂け目へ':'中央の裂け目へ';
  return `${entry} ｜ 受付終了まで${seconds(v.riftRemaining)}秒${votes}`;
 }
 if(v.card==='WM14')return '異界へ移動中'+votes;
 if(v.card==='WM15')return `倒した擬影 ${v.pendingDamage} / 3 ｜ 残り ${v.seconds}秒 ｜ 右端から帰還可${votes}`;
 if(v.card==='WM16'){
  const loss=v.returnLoss>0?`博士に${v.returnLoss}ダメージ`:v.returnLoss===0?'擬影による損傷なし':'';
  const phase=v.exposure?`反撃できる時間 ${(v.exposure/60).toFixed(1)}秒`:
   v.exposureEnded?'反撃終了':v.scene==='outer'?'外界へ帰還':'外界へ帰還中';
  return [loss,phase].filter(Boolean).join(' ｜ ');
 }
 if(v.rewind){
  if(v.rewind.remaining>0)return `HP回復まで${seconds(v.rewind.remaining)}秒`;
  return v.rewind.healed>0?`博士がHPを${v.rewind.healed}回復`:'博士はHPを回復しなかった';
 }
 return '';
}

export function gateEncounterText(gate){
 const seconds=ticks=>(Math.max(0,Math.ceil(ticks/6))/10).toFixed(1);
 const target=gate.run?.member?(gate.run.mine?' ｜ あなたが誘導':` ｜ 誘導：旅人 ${gate.run.member}`):'';
 if(gate.card==='WT03')return `ポーン ${gate.shield} / 3 ｜ ポーンの向こう側へ突進を誘導${target}`;
 if(gate.card==='WT05')return `雷障壁 ${gate.shield} / ${gate.maxShield} ｜ 通常攻撃でも削れる`;
 if(gate.exposure)return `${gate.lureCollision?'津波を中断 ｜ ':''}反撃できる時間 ${seconds(gate.exposure)}秒`;
 if(gate.lureCollision)return gate.exposureEnded?'反撃終了':'クイーンに突進が命中 ｜ 津波を中断';
 if(gate.transfer)return `HP譲渡まで ${(gate.transfer/60).toFixed(1)}秒 ｜ 残り ${gate.revives}回`;
 if(gate.tsunami)return gate.tsunamiDamage?`津波が命中 ｜ ${gate.tsunamiDamage}ダメージ`:'津波が発生';
 if(gate.run&&gate.lure){
  const run=gate.run;
  if(run.goal){
   const launch=run.chargeIn?`突進まで${seconds(run.chargeIn)}秒`:'ジャンプで突進をかわす';
   return `走路固定 ｜ ${launch}${target}`;
  }
  const result=gate.lureMissed?'突進が外れた':'凍結完了';
  const position=run.mine?(run.ready?'この位置を維持':'青い線の右へ'):'誘導役は青い線の右へ';
  const lock=run.lockIn?` ｜ 走路固定まで${seconds(run.lockIn)}秒`:'';
  return `${result} ｜ ${position}${lock}${target}`;
 }
 if(gate.canFrost){
  const remaining=seconds(gate.freezeBy-gate.tick+1);
  const owner=gate.frostOwner&&gate.hold===undefined?`旅人 ${gate.frostOwner}が霜印を使用中`:'';
  const frost=owner||(gate.releaseRequired?'いったんG・ボタンを離す':
   gate.frostReady?`再使用まで${seconds(gate.frostReady)}秒`:'霜印は盤の両端');
  return `凍結 ${gate.freeze} / 100 ｜ ${frost} ｜ 残り ${remaining}秒`;
 }
 if(gate.deadline){
  const remaining=Math.max(0,Math.ceil((gate.deadline-gate.tick)/60));
  return gate.card==='WT17'?`${gate.lureMissed?'誘導失敗':'凍結の受付終了'} ｜ 津波まで ${remaining}秒`:
   `決着まで ${remaining}秒`;
 }
 if(gate.transferResult){
  const king=gate.transferResult.to==='king';
  return `${king?'クイーンからキングへ':'キングからクイーンへ'} ${gate.transferResult.amount} HP ｜ 残り ${gate.revives}回`;
 }
 return '';
}

export function hereticChantText(v){
 const seconds=ticks=>(Math.max(0,Math.ceil(ticks/6))/10).toFixed(1);
 if(v.deadline){
  const remaining=`残り ${seconds(v.deadline-v.tick)}秒`;
  if(v.open)return `結合点を破壊 ｜ 詠唱中断まで本体にあと${v.chant}回 ｜ ${remaining}`;
  const anchors=Array.isArray(v.anchors)?v.anchors:[];
  if(!anchors.length)return `結合点が現れる ｜ ${remaining}`;
  const sides=anchors.map((a,i)=>`${i===0?'左':'右'}の結合点 ${a.hp}/${a.maxhp}`);
  if(v.hole){
   const level=v.hole.upper?'上段':'床側';
   const position=v.hole.fits?'今の高さで通れる':v.hole.upper?'上段へ移動':'床へ降りる';
   sides.push(`押し壁の穴は${level}（${position}）`);
  }
  return [...sides,'片方を壊す',remaining].join(' ｜ ');
 }
 if(v.card==='WH10')return '光背を構築中';
 if(v.card==='WH19'){
  if(v.exposure)return `詠唱を中断 ｜ 反撃できる時間 ${seconds(v.exposure)}秒`;
  if(v.exposureEnded)return '反撃終了';
  return v.exposureOpensIn?`詠唱を中断 ｜ 反撃開始まで${seconds(v.exposureOpensIn)}秒`:'詠唱を中断 ｜ 反撃までもうすぐ';
 }
 if(v.card==='WH18'){
  if(v.failureDamage>0)return `腐敗の衝撃が命中 ｜ ${v.failureDamage}ダメージ`;
  if(v.failureDamage===0)return '腐敗の衝撃の被ダメージなし';
  const remaining=v.trialResult?.anchorsBroken?`詠唱残り ${v.trialResult.remainingChant}`:'結合点が残った';
  return `期限切れ ｜ ${remaining} ｜ 衝撃に備える`;
 }
 return '';
}

const stygianFinaleLabels={
 capitano:{title:'終式',steps:['終点の一閃','低い氷線','高い氷線','締めの扇']},
 xbalanque:{title:'烈日激突',steps:['終点の拳','左の火帯','右の火帯','締めの太陽拳']}
};

export function rerirTrialText(fight){
 if(!fight.trial)return '';
 const count=`第${fight.trial}局面 ｜ 光 ${fight.collected} / 3`;
 const result=fight.trialResult;
 if(!result)return count;
 if(result.protected)return count+' ｜ 最終衝撃を防いだ';
 return count+(result.damage?` ｜ 最終衝撃が命中・${result.damage}ダメージ`:' ｜ 最終衝撃の被ダメージなし');
}

const ronovaVerdictResults={
 gate:'安全門で裁定をしのいだ',down:'終告の裁定で戦闘不能',
 avoided:'終告の裁定を回避した','prior-down':'先に戦闘不能になったため裁定を免れた'
};

export function ronovaVerdictText(fight){
 if(fight.match!=='ronova'||fight.card!=='RN08')return '';
 if(fight.finalVerdict)return ronovaVerdictResults[fight.finalVerdict];
 if(fight.gate)return fight.gate.inside?'安全門の内側':'安全門へ移動';
 return '';
}

export function wandererFinalWindText(fight){
 const wind=fight.finalWind;
 if(!wind)return '';
 const gate=`風標 ${fight.windMarks} / ${fight.windGoal} ｜ 門幅 ${wind.width}px`;
 if(wind.damage!==undefined){
  const result=wind.damage>0?`最後の風が命中・${wind.damage}ダメージ`:'最後の風の被ダメージなし';
  return gate+' ｜ '+result;
 }
 return gate+(fight.safe?.inside?' ｜ 安全門の内側':' ｜ 安全門へ移動');
}

const farkaChainSteps={A:['突き立て','クロス一撃目','クロス二撃目'],B:['突き立て','低い炎','高い風']};

export function farkaChainText(fight){
 const steps=farkaChainSteps[fight.variant];
 if(!steps||!fight.chainResult)return '';
 return fight.chainResult.flatMap((step,i)=>{
  if(step.damage===undefined)return [];
  const result=step.contact?`${step.damage}ダメージ`:'無傷';
  return [`${steps[i]} ${result}`];
 }).join(' ｜ ');
}

export function beidouReplyText(fight){
 const reply=fight.guardReply;
 if(!reply)return '';
 const name=reply.kind==='baited'?'誘い返し':'見切りの一閃';
 const damageText=damage=>damage>0?`${damage}ダメージ`:'被ダメージなし';
 const attack=reply.damage===undefined?name:`${name} ${damageText(reply.damage)}`;
 return reply.waveDamage===undefined?attack:`${attack} ｜ 返し波 ${damageText(reply.waveDamage)}`;
}

export function stygianFinaleText(fight){
 const labels=stygianFinaleLabels[fight.match];
 const damage=fight.finale?.damage;
 if(!labels||!Array.isArray(damage)||!damage.length)return '';
 const lane=fight.safe?
  (fight.safe.inLane?' ｜ 中央の安全路にいる':' ｜ 中央の安全路へ移動'):'';
 if(damage.length<labels.steps.length){
  const loss=damage.at(-1);
  return `${labels.steps[damage.length-1]} ｜ ${loss?`${loss}ダメージ`:'被ダメージなし'}${lane}`;
 }
 const total=damage.reduce((sum,value)=>sum+value,0);
 const hits=damage.filter(value=>value>0).length;
 return hits?`${labels.title} ｜ 被弾 ${hits} / ${damage.length}・計${total}ダメージ`:
  `${labels.title} ｜ 4段の被ダメージなし`;
}

const ARTIFACT_PARTS=['','花','羽','時計','杯','冠'];
const percent=rate=>`${Math.round(rate*1000)/10}%`;
export function artifactOdds(pick){
 const drops=pick.artifacts;
 return drops?`聖遺物${drops.count}個（1個ごとに★5 ${percent(drops.star5)}）`:'';
}
export function firstArtifactText(pick){
 return `部位を選べる聖遺物1個（★${pick.firstFloor}${pick.firstFloor>=5?'確定':'以上'}）`;
}
export function artifactResult(reward){
 const items=Object.values(reward?.artifacts??{});
 if(!items.length)return '';
 const label=item=>`${ARTIFACT_PARTS[item.slot]}★${item.rarity}`;
 const regular=items.filter(item=>!item.first).map(label);
 const bonus=items.find(item=>item.first);
 const held=items.some(item=>!item.bag)?'（バッグ満杯。町で空きを作り、聖遺物バッグの「未回収品を取り寄せる」で受取）':'';
 return ` ｜ 聖遺物 ${regular.join('・')}${bonus?` ｜ 初回 ${label(bonus)}`:''}${held}`;
}

export function initEndgameUI(action){
 const renderArtifactDomain=initArtifactDomainUI(action);
 const get=id=>document.getElementById(id);
 const desk=get('endgameDesk'),run=get('endgameRun'),status=get('endgameRunStatus');
 const next=get('abyssNext'),weekly=get('endgameWeekly'),personal=get('endgamePersonal');
 const abyssButtons={entry:get('abyssEntry'),elite:get('abyssElite'),upper:get('abyssUpper')};
 const weeklyDesk=get('weeklyDesk'),weeklyDifficulty=get('weeklyDifficulty'),weeklyStart=get('weeklyChallengeStart');
 const weeklyDetails=get('weeklyChallengeDetails'),weeklyRecord=get('weeklyChallengeRecord'),weeklyResult=get('weeklyChallengeResult');
 const weeklyEntranceInfo=get('weeklyEntranceInfo');
 const weeklyAttackWarning=get('weeklyAttackWarning');
 const goals=get('endgameGoals'),goalHelp=get('endgameGoalHelp');
 const gearCandidates=get('endgameGearCandidates');
 const gearParts=['','花 HP','羽 ATK','時計 ATK','杯 元素ダメージ','冠 会心ダメージ'];
 const duelDesk=get('stygianDesk'),duelMode=get('stygianMode'),duelStart=get('stygianStart');
 const duelBattle=get('stygianBattle'),duelHp=get('stygianHp');
 const mechanic=get('stygianMechanic'),lamp=get('stygianLamp');
 const lives=get('stygianLives'),life=get('stygianLife'),aid=get('stygianAid');
 let duel,previousDuel='';
 let weeklyChallenge,weeklySignature='';
 const recentWeeklyModes=new Map();
 const companion={amber:'アンバー',columbina:'コロンビーナ',wanderer:'放浪者',beidou:'北斗',
  ayaka:'綾華',emilie:'エミリエ',kachina:'カチーナ',mitya:'ミティヤ'};
 const goalLabels={gear:'狙うセットから、より主能力の高い聖遺物を装備する',
  discover:'新しい高難度・隠しエリアへ入るか、隠し入口を発見する',
  boss:'好きなボスを初めて倒すか、自分の最速タイムを更新する'};
 const record=r=>`${(r.bestTicks/60).toFixed(1)}秒・${companion[r.companion]}同行・${r.clears}勝`;
 let previousDesk='';
 const amount=value=>value.toLocaleString();
 const hpLabel=pick=>`HP ${amount(pick.hp)}${pick.draftHp?'（比較版）':''}`;
 const weeklySlotField=get('weeklyFirstSlotField'),weeklySlot=get('weeklyFirstSlot');
 const duelSlotField=get('stygianFirstSlotField'),duelSlot=get('stygianFirstSlot');
 // The player's own pick wins over the suggested empty/weakest slot once they touch the selector.
 let weeklySlotPicked=false,duelSlotPicked=false;
 weeklySlot.onchange=()=>{weeklySlotPicked=true};
 duelSlot.onchange=()=>{duelSlotPicked=true};
 function updateWeeklySelection(){
  const pick=weeklyChallenge?.modes.find(mode=>mode.id===weeklyDifficulty.value);
  if(!pick)return;
  weeklyStart.disabled=!pick.available;
  weeklySlotField.hidden=!!pick.record||!pick.artifacts;
  if(!weeklySlotPicked&&weeklyChallenge.firstSlot)weeklySlot.value=String(weeklyChallenge.firstSlot);
  const rewards=`勝利 ${amount(pick.xp)} EXP・${amount(pick.mora)}モラ${pick.artifacts?`・${artifactOdds(pick)}`:''}${pick.record?'':` ｜ 初回追加 ${amount(pick.firstXp)} EXP・${amount(pick.firstMora)}モラ${pick.artifacts?`・${firstArtifactText(pick)}`:''}`}`;
  const pending=weeklyChallenge.wait>0?` ｜ 再出現まで ${weeklyChallenge.wait}秒`:'';
  weeklyDetails.textContent=`必要Lv${pick.level} ｜ ${hpLabel(pick)} ｜ こちらの与ダメージ×${pick.attackFactor} ｜ ${rewards}${pending}`;
  weeklyAttackWarning.hidden=!weeklyChallenge.attackBlocked;
  weeklyRecord.hidden=!pick.record;
  weeklyRecord.textContent=pick.record?`${pick.name}の戦績　${record(pick.record)}`:'';
 }
 weeklyDifficulty.onchange=()=>{
  if(weeklyChallenge)recentWeeklyModes.set(weeklyChallenge.id,weeklyDifficulty.value);
  updateWeeklySelection();
 };
 weeklyStart.onclick=()=>{
  if(!weeklyChallenge||weeklyStart.disabled)return;
  action(`weekly_start:${weeklyChallenge.id}:${weeklyDifficulty.value}${weeklySlotField.hidden?'':`:${weeklySlot.value}`}`);
  weeklyStart.blur();
 };
 function updateDuelSelection(){
  const pick=duel?.modes.find(mode=>mode.id===duelMode.value);
  if(!pick)return;
  duelStart.disabled=!pick.available;
  duelSlotField.hidden=!!pick.record;
  if(!duelSlotPicked&&duel.firstSlot)duelSlot.value=String(duel.firstSlot);
  const hp=pick.secondHp?`第一幕 ${hpLabel(pick)}・第二幕 HP ${amount(pick.secondHp)}`:hpLabel(pick);
  get('stygianReward').textContent=pick.available
   ? `${hp} ｜ 勝利 ${amount(pick.xp)}EXP・${amount(pick.mora)}モラ・${artifactOdds(pick)} Lv${pick.itemLevel}${pick.record?'':` ｜ 初回は+${amount(pick.firstXp)}EXP・+${amount(pick.firstMora)}モラ・${firstArtifactText(pick)}`}`
   : `Lv${pick.level}で挑戦できます ｜ ${hp}`;
  const history=get('stygianRecord');
  history.hidden=!pick.record;
  const skill=pick.record?.mainSkill;
  const primary=({normal:'通常攻撃',support:'ギミック支援'})[skill]||skill;
  if(pick.record)history.textContent=`自己記録 ${record(pick.record)} ｜ 主力 ${primary}`;
 }
 duelMode.onchange=updateDuelSelection;
 duelStart.onclick=()=>{
  if(!duel||duelStart.disabled)return;
  action(`stygian_start:${duel.id}:${duelMode.value}:${get('stygianSet').value}${duelSlotField.hidden?'':`:${duelSlot.value}`}`);
  duelStart.blur();
 };

 for(const [mode,el] of Object.entries(abyssButtons)){
  el.onclick=()=>{action(`abyss_start:${mode}:${get('abyssSet').value}`);el.blur()};
 }
 return function update(frame){
  renderArtifactDomain(frame.artifactDomain);
  const entry=frame.weeklyDesk;
  weeklyDesk.hidden=!entry;
  if(entry){
   const changed=weeklyChallenge?.id!==entry.id;
   weeklyChallenge={...entry,wait:Math.ceil(entry.remaining),attackBlocked:frame.artifactAttackBlocked};
   if(changed){
    get('weeklyChallengeName').textContent=entry.name;
    weeklyDifficulty.replaceChildren(...entry.modes.map(rank=>new Option(rank.name,rank.id)));
    const remembered=entry.modes.find(rank=>rank.id===recentWeeklyModes.get(entry.id)&&rank.level<=frame.progression?.level);
    const cleared=entry.modes.findLast(rank=>rank.record&&rank.level<=frame.progression?.level);
    weeklyDifficulty.value=(remembered||cleared||entry.modes.find(rank=>rank.available)||entry.modes[0]).id;
   }
   const signature=JSON.stringify([entry.id,entry.modes,weeklyChallenge.wait,entry.storyRecord,entry.resistance,weeklyChallenge.attackBlocked]);
   if(signature!==weeklySignature){
    weeklySignature=signature;
    for(const [index,rank] of entry.modes.entries()){
     const label=rank.record?`${rank.name}（${rank.record.clears}勝）`:rank.name;
     const option=weeklyDifficulty.options[index];
     if(option.textContent!==label)option.textContent=label;
    }
    const entrance=[entry.storyRecord&&`本編戦 ${entry.storyRecord.clears}勝`,entry.resistance].filter(Boolean).join(' ｜ ');
    weeklyEntranceInfo.hidden=!entrance;
    if(weeklyEntranceInfo.textContent!==entrance)weeklyEntranceInfo.textContent=entrance;
    updateWeeklySelection();
   }
  }else{
   weeklyChallenge=null;
   weeklySignature='';
  }
  const weeklyReward=frame.weeklyBoss?.reward;
  weeklyResult.hidden=!weeklyReward;
  const resultText=weeklyReward?`${frame.weeklyBoss.difficulty?frame.weeklyBoss.difficulty+' ':''}勝利 ｜ ${amount(weeklyReward.xp)} EXP・${amount(weeklyReward.mora)}モラ${weeklyReward.first?' ｜ 初回追加分を含む':''}${artifactResult(weeklyReward)}`:'';
  if(weeklyResult.textContent!==resultText)weeklyResult.textContent=resultText;
  const fight=frame.endgameRun;
  run.hidden=!fight;desk.hidden=!frame.endgameDesk||!!frame.growthTrial;
  duel=frame.stygianDesk;
  duelDesk.hidden=!duel||!!frame.growthTrial;
  if(!duelDesk.hidden){
   const signature=JSON.stringify(duel);
   if(signature!==previousDuel){
    const before=duelMode.value;
    get('stygianName').textContent=duel.name;
    duelMode.replaceChildren(...duel.modes.map(mode=>new Option(`${mode.name} Lv${mode.level}〜`,mode.id)));
    if(duel.modes.some(mode=>mode.id===before))duelMode.value=before;
    previousDuel=signature;
    updateDuelSelection();
   }
  }
  duelBattle.hidden=!fight?.match;
  if(fight?.match){
   const health=frame.boss;
   duelHp.max=health.maxhp;
   duelHp.value=health.hp;
   get('stygianHealth').textContent=`${fight.mode}${fight.stageName?` ｜ ${fight.stageName}`:''} ｜ HP ${health.hp} / ${health.maxhp}`;
   get('stygianClock').textContent=fight.status==='fighting'
    ? (fight.remaining!==undefined?`残り ${Math.ceil(fight.remaining)}秒`:'') : fight.elapsed?`${fight.elapsed.toFixed(1)}秒`:'';
   get('stygianDialogue').textContent=fight.targetSlot!==undefined&&fight.phase==='cast'
    ? `攻撃対象　プレイヤー ${fight.targetSlot}${fight.locked?'（確定）':''}`
    : fight.dialogue||fight.chain?.join(' → ')||'';
   const active=fight.status==='fighting';
   const roadProgress=fight.road?.total!==undefined;
   const finale=stygianFinaleText(fight);
   const verdict=ronovaVerdictText(fight);
   const chain=farkaChainText(fight);
   const reply=beidouReplyText(fight);
   mechanic.hidden=!active||(fight.ward===undefined&&fight.trial===undefined&&fight.found===undefined
    &&!roadProgress&&fight.windMarks===undefined&&!finale&&!verdict&&!chain&&!reply);
   if(!mechanic.hidden){
    mechanic.textContent=finale || rerirTrialText(fight) || verdict || wandererFinalWindText(fight) || chain || reply || (roadProgress ? `通過 ${fight.road.passed} / ${fight.road.total}`
     : fight.windMarks!==undefined ? `風標 ${fight.windMarks} / ${fight.windGoal}${fight.markTime?` ｜ 残り ${Math.ceil(fight.markTime/60)}秒`:''}`
     : fight.found!==undefined ? `命の影 ${fight.found} / ${fight.goal}${fight.untilTick?` ｜ 残り ${Math.ceil(fight.untilTick/60)}秒`:''}`
     : `結界 ${fight.ward} / 2`);
   }
   lamp.hidden=!active||!fight.lampVisible;
   lamp.disabled=frame.paused;
   lamp.classList.toggle('accent',!!fight.lampReady);
   lives.hidden=fight.life===undefined;
   if(!lives.hidden){
    life.max=fight.maxLife;
    life.value=fight.life;
    get('stygianLifeText').textContent=`命 ${fight.life} / ${fight.maxLife}`;
    get('stygianFuel').textContent=`復活の灯 ${fight.lamps} / ${fight.maxLamps}`;
    aid.hidden=!fight.aidVisible;
    aid.disabled=frame.paused||!fight.aidReady;
    get('stygianAidHint').textContent=fight.aidVisible&&!fight.aidReady&&fight.aidTicks===undefined
     ? '相方のそばで救助できます' : '';
   }
  }
  if(fight){
   next.hidden=fight.kind!=='abyss'||fight.status!=='between';
   const prize=fight.matchReward;
   const result=fight.match?(fight.status==='clear'
    ? (prize?`勝利 ｜ ${prize.xp.toLocaleString()}EXP・${prize.mora.toLocaleString()}モラ・${prize.set}${artifactResult(prize)}`:'勝利 ｜ 個人報酬の対象外')
    :fight.status==='spectate'?'味方の挑戦を観戦しています。'
    :fight.gathering!==undefined?`同じ難度で仲間を待っています ｜ あと${fight.gathering}秒`
    : fight.status==='failed'?(fight.phase==='spectate'?fight.hint
      :fight.remaining===0?'時間切れ。入口から再挑戦できます。':'挑戦終了。入口から再挑戦できます。')
    :fight.hint)
    :fight.status==='clear'?`突破：${fight.reward?`星${fight.stars}・${fight.reward}`:'自己記録を保存しました'}`:
    fight.status==='failed'?'挑戦終了。入口から再挑戦できます。':
    fight.kind==='abyss'?`${fight.mode} ${fight.room}/${fight.roomCount}・${fight.name} ｜ 残り ${Math.ceil(fight.remaining)}秒・${fight.targets}体${fight.armored?' ｜ 装甲のある精鋭には元素攻撃':''}`:
     'ファルカの通常模擬戦。突進は進路を空け、低い斬撃は跳んで回避。攻撃後の隙を狙います。';
   if(status.textContent!==result)status.textContent=result;
  }
  if(desk.hidden)return;
  const all=frame.endgame,quest=frame.story.quests['growth-next-goal'];
  const signature=JSON.stringify([frame.endgameDesk,all,quest,frame.progression?.level,frame.companion?.id]);
  if(signature===previousDesk)return;
  previousDesk=signature;
  const graph=frame.storyGraph;
  weekly.replaceChildren(...frame.endgameDesk.weekly.map(boss=>{
   const li=document.createElement('li');
   const entrances=graph.nodes.filter(node=>node.exits.some(edge=>edge.to===boss.node)).map(node=>node.name);
   const route=entrances.length?entrances.join('・')+'から':'入口は探索で確認';
   const best=all?.bosses?.[boss.id];
   li.textContent=`${boss.name} Lv${boss.level} ｜ ${route}${best?` ｜ ${record(best)}`:''}`;
   return li;
  }));
  const results=[];
  for(const [id,button] of Object.entries(abyssButtons)){
   const mode=frame.endgameDesk.abyss[id];
   button.hidden=!mode;
   if(!mode)continue;
   button.disabled=!mode.available;
   button.textContent=`深境螺旋・${mode.name}${mode.provisional?'（試作）':''}${mode.soloBlock?'・ソロ専用':mode.level&&!mode.available?`・Lv${mode.level}〜`:''}`;
   const best=all?.abyss?.[id];
   if(best)results.push(`螺旋${mode.name} 星${best.bestStars}・${record(best)}`);
  }
  if(all?.bosses?.farka)results.push(`幽境ファルカ 通常・${record(all.bosses.farka)}`);
  personal.hidden=results.length===0;
  personal.textContent=results.join(' ／ ');
  goals.hidden=!quest||quest.status!=='active';
  const complete=quest?.count===2;
  goalHelp.textContent=complete?'目標達成。アンバーに報告できます。':all?.goal?`今の目標　${goalLabels[all.goal]}`:'次の目標を一つ選べます。';
  for(const button of goals.querySelectorAll('button'))button.disabled=complete;
  const gear=frame.endgameDesk.gear;
  gearCandidates.hidden=!gear;
  if(gear){
   const items=Object.values(gear.items);
   const label=document.createElement('span');
   const owner=gear.actor===1?'旅人':(companion[frame.companion?.id]??'同行者');
   label.textContent=items.length?`${owner}が装備できる${gear.set}`:`${owner}の${gear.set}に更新候補がありません。`;
   gearCandidates.replaceChildren(label,...items.map(item=>{
    const button=document.createElement('button');
    button.type='button';
    button.dataset.gearCandidate=item.id;
    const value=n=>n===undefined?'空き':amount(n)+(item.slot>2?'%':'');
    button.textContent=`${gearParts[item.slot]} ${value(item.before)} → ${value(item.after)} を比較`;
    button.onclick=()=>{
     action(`artifact_compare:${item.id}`);
     const preview=get('artifactPreview');
     preview.closest('details').open=true;
     preview.scrollIntoView({block:'center'});
    };
    return button;
   }));
  }
 };
}
