import React from 'react';
import {
  AbsoluteFill, Audio, Composition, Img, OffthreadVideo, Sequence, interpolate, registerRoot,
  staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';

function MotionReel({title, scenes, audio, style, words}) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const ms = frame * 1000 / fps;
  const active = words.findIndex(({startMs, endMs}) => ms >= startMs && ms < endMs);
  const group = active < 0 ? [] : words.filter(word => word.group === words[active].group);
  const accent = style?.accent ?? '#ffc98b';
  const opening = ms < (style?.openingMs ?? 1400);
  return <AbsoluteFill style={{backgroundColor: '#101015', fontFamily: 'Arial, sans-serif'}}>
    {scenes.map((shot, index) => {
      const from = Math.round(shot.start * fps / 1000);
      const duration = Math.round(shot.end * fps / 1000) - from;
      const transition = index > 0 && index % 3 === 0 ? Math.max(0, 1 - (frame-from)/4) * .18 : 0;
      return <Sequence key={shot.video} from={from} durationInFrames={duration}>
        <OffthreadVideo muted src={staticFile(shot.video)} style={{width:'100%', height:'100%', objectFit:'cover'}} />
        <AbsoluteFill style={{backgroundColor:'#120e12',opacity:transition}} />
      </Sequence>;
    })}
    <Audio src={staticFile(audio)} volume={1} />
    {style && <Audio src={staticFile(style.score)} volume={.11} />}
    <Audio src={staticFile('cut-cues.wav')} volume={.58} />
    <AbsoluteFill style={{background:'linear-gradient(180deg,#13152275,transparent 22%,transparent 66%,#131522cf 100%)'}} />
    {opening && <div style={{position:'absolute', top:136, left:76, right:180,
      color:'#fff8e7', fontSize:38, letterSpacing:2, fontWeight:800,
      textShadow:'0 2px 16px #09101e'}}>{title}</div>}
    {group.length > 0 && <div style={{position:'absolute', bottom:284, left:76, right:168,
      textAlign:'center', fontSize:66, lineHeight:1.1, fontWeight:850, color:'#fff9ec',
      WebkitTextStroke:'2px #16131d', textShadow:'0px 3px 8px #141321',
      backgroundColor:'#16131dea', borderRadius:21, padding:'19px 25px', overflowWrap:'anywhere'}}>
      {group.map((word) => <span key={word.startMs} style={{color:words[active]===word ? accent : undefined}}>{word.text}{' '}</span>)}
    </div>}
  </AbsoluteFill>;
}

function IllustratedReel({title, scenes, captions, audio, style}) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const time = frame * 1000 / fps;
  const scene = scenes.find(({end}) => time < end) ?? scenes.at(-1);
  const caption = captions.find(({startMs, endMs}) => time >= startMs && time < endMs);
  const elapsed = time - scene.start;
  const index = scenes.indexOf(scene);
  const cutaway = style && (index === 0 ? style.openingMs : style.cutawayMs);
  const detail = style && index < scenes.length - 1 && scene.end - scene.start - cutaway > 420 && elapsed >= cutaway;
  const zoom = interpolate(elapsed, [0, scene.end - scene.start], [1.02, 1.02 + (style?.zoom ?? .16)], {extrapolateRight: 'clamp'});
  const reveal = interpolate(elapsed, [0, 360], [24, 0], {extrapolateRight: 'clamp'});
  const accent = style?.accent ?? '#ead7a4';
  return <AbsoluteFill style={{backgroundColor: '#0b1616', color: '#fff7e6', fontFamily: 'Georgia, serif'}}>
    <Audio src={staticFile(audio)} />
    {style && <Audio src={staticFile(style.score)} volume={f => .13 * Math.min(1, f / 20)} />}
    <Img src={staticFile(scene.image)} style={{
      width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom + (detail ? .17 : 0)})`,
      transformOrigin: style && detail ? (index === 0 ? '46% 42%' : '58% 56%') : 'center',
      objectPosition: scene.position, filter: style ? `saturate(${style.saturation})` : undefined,
    }} />
    <AbsoluteFill style={{background: style ? 'linear-gradient(180deg, #071211a8, transparent 34%, transparent 51%, #081512ec 97%)' : 'linear-gradient(180deg, #071211ce, transparent 35%, #07121140 55%, #071211 90%)'}} />
    <div style={{position: 'absolute', top: style ? 98 : 90, left: 48, right: style ? 92 : 48, borderTop: `2px solid ${accent}`,
      paddingTop: style ? 20 : 23, fontSize: style ? 25 : 29, letterSpacing: '0.07em', overflowWrap: 'anywhere'}}>{title}</div>
    <div style={{position: 'absolute', bottom: 290, left: 48, right: 66,
      transform: `translateY(${reveal}px)`, fontSize: 62, fontWeight: 700, lineHeight: 1.04,
      color: style ? accent : undefined, textShadow: '0 2px 14px #000', overflowWrap: 'anywhere'}}>{scene.heading}</div>
    {caption && <div style={{position: 'absolute', left: 48, right: 66, bottom: 135, fontFamily: 'Arial, sans-serif',
      fontSize: style ? 33 : 35, fontWeight: 600, lineHeight: 1.25, padding: '10px 15px', backgroundColor: '#071211e8',
      overflowWrap: 'anywhere'}}>{caption.text}</div>}
  </AbsoluteFill>;
}

const Reel = (props) => props.production ? <MotionReel {...props} /> : <IllustratedReel {...props} />;

registerRoot(() => <Composition id="JarvisReel" component={Reel} width={720} height={1280}
  fps={30} durationInFrames={30}
  calculateMetadata={({props}) => ({durationInFrames: Math.ceil(props.durationMs * 30 / 1000),
    ...(props.production ? {width:1080,height:1920} : {})})} />);
