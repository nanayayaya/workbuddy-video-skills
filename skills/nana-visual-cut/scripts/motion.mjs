// Stateless frame functions. Units are frames, pixels, radians, as indicated.
// A clamped progress of zero is not an event gate: use pulse() for temporary actions.
const unit = x => Math.min(1, Math.max(0,x));
export function progress(f,start,duration){
  if(!(duration>0)) throw Error('duration must be positive');
  const t=unit((f-start)/duration);
  return t*t*t*(10+t*(-15+6*t));
}
export function move(f,start,duration,a,b){
  return a+(b-a)*progress(f,start,duration);
}
export function pulse(f,start,duration,amplitude=1){
  if(!(duration>0) || f<=start || f>=start+duration)return 0;
  const t=(f-start)/duration;
  return amplitude*16*t*t*(1-t)*(1-t);
}
// Local object only. Never apply to the camera, whole canvas, evidence or subtitles.
export function land(f,start,duration,strength=.025){
  let s=pulse(f,start,duration,Math.max(0,Math.min(strength,.04)));
  return {scaleX:1+s,scaleY:1/(1+s)};
}
// One persistent subject, mapped between two rectangles. Use the same anchor for both.
export function match(f,start,duration,from,to,arc=0){
  const t=progress(f,start,duration);
  const blend=k=>from[k]+(to[k]-from[k])*t;
  return {x:blend('x'),y:blend('y')-4*t*(1-t)*arc,width:blend('width'),height:blend('height')};
}
// Camera travels along its optical axis. Orient it at a fixed subject in the host renderer.
// focal distance and sensor units cancel; the anchor's height is invariant.
export function dolly(f,start,duration,d0,d1,fov0){
  if(!(d0>0 && d1>0 && fov0>0 && fov0<Math.PI))throw Error('positive distance, FOV in radians');
  const distance=move(f,start,duration,d0,d1);
  return {distance,fov:2*Math.atan(d0*Math.tan(fov0/2)/distance)};
}
// Stratified inspection indices around a critical moment, including frame -1/+1.
export function samples(at,total){
  return [...new Set([-3,-2,-1,0,1,2,3,6,12].map(i=>Math.min(total-1,Math.max(0,at+i))))];
}
