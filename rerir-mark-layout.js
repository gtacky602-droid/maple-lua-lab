// Lua has already excluded the owner, other actors, enemy HP bars and the screen edge.
export function rerirMarkShift(mark, canvas) {
  const screen=canvas.getBoundingClientRect();
  if(!screen.width || !screen.height)return null;
  const obstacles=[];
  for(const el of canvas.parentElement.querySelectorAll('.topline .card,.location,#stygianHealth,#stygianHp,#stygianMechanic,#endgameRunStatus')){
    const b=el.getBoundingClientRect();
    if(!b.width || !b.height || b.top>=screen.bottom || b.bottom<=screen.top)continue;
    obstacles.push([(b.left-screen.left)*960/screen.width,(b.top-screen.top)*540/screen.height,
                    (b.right-screen.left)*960/screen.width,(b.bottom-screen.top)*540/screen.height]);
  }
  const [firstX,firstY]=mark.places[0];
  for(const [x,y] of mark.places){
    if(obstacles.every(([l,t,r,b])=>x>=r+2 || x+34<=l || y>=b+2 || y+34<=t)){
      return {x:x-firstX,y:y-firstY};
    }
  }
  return null;
}
