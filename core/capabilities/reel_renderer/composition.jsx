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

function Tutorial({scenes, captions, audio}) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const ms = frame * 1000 / fps;
  const index = scenes.findIndex(({end}) => ms < end);
  const active = index < 0 ? scenes.length - 1 : index;
  const scene = scenes[active];
  const progress = Math.min(1, Math.max(0, (ms - scene.start) / (scene.label === 'Output' ? 1050 : 620)));
  const caption = captions.find(({startMs, endMs}) => ms >= startMs && ms < endMs);
  const accent = ['#82e9ff', '#f5d59a', '#a9edc0', '#b9ccff'][active];
  return <AbsoluteFill style={{background:'radial-gradient(ellipse at top left,#183349,#0a121d 65%)',
    color:'#eff7ff', fontFamily:'Arial,sans-serif', padding:'150px 85px', boxSizing:'border-box'}}>
    <Audio src={staticFile(audio)} />
    <div style={{fontSize:30, fontWeight:700, color:accent}}>AI &amp; Tech Academy</div>
    <div style={{display:'flex', gap:12, marginTop:28}}>
      {scenes.map((_, i) => <div key={i} style={{height:7,borderRadius:8,flex:1,
        background:i <= active ? accent : '#24384c'}} />)}
    </div>
    <div style={{fontSize:76, lineHeight:1.08, fontWeight:800, marginTop:102, maxWidth:820}}>{scene.heading}</div>
    <div style={{position:'absolute', top:660, left:85, right:100, border:'2px solid #31536d',
      background:'#111f2d', borderRadius:28, overflow:'hidden'}}>
      <div style={{background:'#1b3043', color:accent, padding:'24px 34px', fontSize:33, fontWeight:700}}>{scene.label}</div>
      <pre style={{margin:0, padding:'32px 34px', minHeight:376, fontSize:active === 0 ? 34 : 38,
        lineHeight:1.28, color:'#e8f2f7', whiteSpace:'pre-wrap', overflowWrap:'anywhere'}}>
        {scene.code.slice(0, Math.ceil(progress * scene.code.length))}
        {progress < 1 && <span style={{color:accent}}>▎</span>}
      </pre>
    </div>
    {caption && <div style={{position:'absolute', bottom:295, left:85, right:145, textAlign:'center',
      fontSize:46, lineHeight:1.2, padding:'16px 28px', background:'#101c29', borderRadius:20}}>{caption.text}</div>}
  </AbsoluteFill>;
}

const Reel = (props) => props.tutorial ? <Tutorial {...props} />
  : props.production ? <MotionReel {...props} /> : <IllustratedReel {...props} />;

registerRoot(() => <Composition id="JarvisReel" component={Reel} width={720} height={1280}
  fps={30} durationInFrames={30}
  calculateMetadata={({props}) => ({durationInFrames: Math.ceil(props.durationMs * 30 / 1000),
    ...(props.production || props.tutorial ? {width:1080,height:1920} : {})})} />);
