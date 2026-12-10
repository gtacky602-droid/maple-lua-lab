(card) => {
  const $ = id => document.getElementById(id);
  for (const [idx, name, role] of [[1,'旅人','操作中'],[2,'アンバー','AI 同行']]) {
    $('a'+idx).innerHTML = '<small>'+role+'</small><strong>'+name+' <small>140 / 140</small></strong><div class="bar"><i style="width:100%"></i></div>';
  }
  for (const id of ['endgameRun','stygianBattle','stygianMechanic']) $(id).hidden=false;
  $('endgameRunStatus').textContent='レリル　第二幕　深淵の長槍';
  $('stygianHealth').textContent='通常 ｜ 第二幕　深淵の長槍 ｜ HP 345 / 2470';
  $('stygianMechanic').textContent=(card==='RR09'?'第1局面':'第2局面')+' ｜ 光 3 / 3';
  document.querySelector('.location').textContent='霧と月の狩場';
  const canvas=$('game'), screen=canvas.getBoundingClientRect();
  const measured={};
  for (const key of ['#a1','#a2','.location','#stygianHealth','#stygianHp','#stygianMechanic','#endgameRunStatus']){
    const b=document.querySelector(key).getBoundingClientRect();
    measured[key]=b.width&&b.height?[b.left-screen.left,b.top-screen.top,b.right-screen.left,b.bottom-screen.top].map(n=>Math.round(n*960/screen.width*100)/100):null;
  }
  window.drawSample=async p=>{
    const c=canvas.getContext('2d');
    c.fillStyle='#391f39';c.fillRect(0,0,960,540);
    c.fillStyle='#9b7898';c.fillRect(0,480,960,3);c.fillRect(380,372,200,3);
    for (const d of p.draws) {
      c.save();c.globalAlpha=d.opacity??1;
      if(d.kind==='rect') {
        c.fillStyle=d.color;c.translate(d.x,d.y);if(d.rotation)c.rotate(d.rotation);c.fillRect(0,0,d.w,d.h);
      }else if(d.kind==='text'){
        c.font='bold '+d.size+'px "Yu Gothic UI",sans-serif';c.textAlign='center';c.lineWidth=3;c.strokeStyle='#2a484868';c.strokeText(d.text,d.x,d.y);c.fillStyle=d.color;c.fillText(d.text,d.x,d.y);
      }
      c.restore();
    }
    const icon=new Image();icon.src=p.icons[p.second?1:0];await icon.decode();
    c.drawImage(icon,p.box[0],p.box[1]);c.strokeStyle='#63efac';c.strokeRect(p.box[0]-.5,p.box[1]-.5,33,33);
    c.strokeStyle='#8bd4ff';c.strokeRect(p.arrow[0],p.arrow[1],p.arrow[2]-p.arrow[0],p.arrow[3]-p.arrow[1]);
  };
  return measured;
}
