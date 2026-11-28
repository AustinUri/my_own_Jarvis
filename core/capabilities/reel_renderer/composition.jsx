import React from 'react';
import {
  AbsoluteFill, Audio, Composition, Img, interpolate, registerRoot,
  staticFile, useCurrentFrame, useVideoConfig,
} from 'remotion';

function Reel({title, scenes, captions, audio}) {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const time = frame * 1000 / fps;
  const scene = scenes.find(({end}) => time < end) ?? scenes.at(-1);
  const caption = captions.find(({startMs, endMs}) => time >= startMs && time < endMs);
  const elapsed = time - scene.start;
  const zoom = interpolate(elapsed, [0, scene.end - scene.start], [1.02, 1.18], {extrapolateRight: 'clamp'});
  const reveal = interpolate(elapsed, [0, 360], [24, 0], {extrapolateRight: 'clamp'});
  return <AbsoluteFill style={{backgroundColor: '#0b1616', color: '#fff7e6', fontFamily: 'Georgia, serif'}}>
    <Audio src={staticFile(audio)} />
    <Img src={staticFile(scene.image)} style={{
      width: '100%', height: '100%', objectFit: 'cover', transform: `scale(${zoom})`,
      objectPosition: scene.position,
    }} />
    <AbsoluteFill style={{background: 'linear-gradient(180deg, #071211ce, transparent 35%, #07121140 55%, #071211 90%)'}} />
    <div style={{position: 'absolute', top: 90, left: 48, right: 48, borderTop: '2px solid #ead7a4',
      paddingTop: 23, fontSize: 29, letterSpacing: '0.07em', overflowWrap: 'anywhere'}}>{title}</div>
    <div style={{position: 'absolute', bottom: 290, left: 48, right: 66,
      transform: `translateY(${reveal}px)`, fontSize: 62, fontWeight: 700, lineHeight: 1.04,
      textShadow: '0 2px 14px #000', overflowWrap: 'anywhere'}}>{scene.heading}</div>
    {caption && <div style={{position: 'absolute', left: 48, right: 66, bottom: 135, fontFamily: 'Arial, sans-serif',
      fontSize: 35, fontWeight: 600, lineHeight: 1.25, padding: '10px 15px', backgroundColor: '#071211e8',
      overflowWrap: 'anywhere'}}>{caption.text}</div>}
  </AbsoluteFill>;
}

registerRoot(() => <Composition id="JarvisReel" component={Reel} width={720} height={1280}
  fps={30} durationInFrames={30}
  calculateMetadata={({props}) => ({durationInFrames: Math.ceil(props.durationMs * 30 / 1000)})} />);
