"""Record attack/preview intervals and pixel errors from one observed cast per facing."""
from audit_boss_geometry import compare, overlay, rectangles

def span(periods,t):
    if periods and periods[-1][1]==t-1:periods[-1][1]=t
    else:periods.append([t,t])

def measure(replay,out,name):
    t=0;active=[];warnings=[];hit_ticks=[];failed=[];worst=-1;worst_tick=None;state=[]
    while True:
        frame=replay(t)
        if not frame:break
        hits,draw,warning,total,*info=frame
        if info and (not state or state[-1][1:]!=info):state.append([t,*info])
        h,d=rectangles(hits),rectangles(draw)
        if len(warning):span(warnings,t)
        if h:span(hit_ticks,t)
        if h or d:
            m=compare(h,d)
            error=m['invisible_area_px']+m['visual_only_area_px']
            if error or bool(h)!=bool(d):failed.append(t)
            active.append([t,m['invisible_area_px'],m['visual_only_area_px'],m['invisible_max_distance_px'],m['visual_only_max_distance_px']])
            if error>worst:
                worst=error;worst_tick=t;worst_rects=h,d
        t+=1
    if worst_tick is not None:overlay(out/(name+'.png'),*worst_rects)
    return {**({'stateChanges':state} if state else {}),'ticks':t,'warnings':warnings,'hits':hit_ticks,'failedTicks':failed,'activeFrames':active,'overlayTick':worst_tick}
