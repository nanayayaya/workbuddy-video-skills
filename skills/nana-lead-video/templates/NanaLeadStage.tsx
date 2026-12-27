import React from 'react';
import {AbsoluteFill,useVideoConfig,useCurrentFrame} from 'remotion';
import {WithGlobalTimeline,TimelineChapter} from './GlobalTimeline';
export function NanaLeadStage({chapters,brand,children}:{chapters:TimelineChapter[],brand:string,children:(g:{frame:number,time:number,vertical:boolean,w:number,h:number,rail:number,margin:number,captionY:number})=>React.ReactNode}){
  const {width:w,height:h,fps}=useVideoConfig();
  const frame=useCurrentFrame(), vertical=w<h;
  const g={frame,time:frame/fps,vertical,w,h,rail:Math.round(42*(vertical?1.04:h/1080)),margin:Math.round(w*(vertical ? .068 : .045)),captionY:Math.round(h*(vertical ? .80 : .88))};
  return <WithGlobalTimeline brand={brand} chapters={chapters}>
    <AbsoluteFill style={{overflow:'hidden'}}>{children(g)}</AbsoluteFill>
  </WithGlobalTimeline>;
}

