import React from "react";
import {
  registerRoot,
  Composition,
  AbsoluteFill,
  useVideoConfig,
  useCurrentFrame,
  interpolate,
  Easing,
  staticFile,
  delayRender,
  continueRender,
  cancelRender,
} from "remotion";

function Film({ look, tokens, reduced }) {
  const [pending] = React.useState(() => delayRender("Load Noto Sans SC"));
  React.useEffect(() => {
    const face = new FontFace("Director SC", "url(" + staticFile("sc720.ttf") + ")", {
      weight: "720",
    });
    face
      .load()
      .then((loaded) => {
        document.fonts.add(loaded);
        continueRender(pending);
      })
      .catch(cancelRender);
  }, [pending]);
  const frame = useCurrentFrame(),
    { width, height, durationInFrames } = useVideoConfig();
  const u = reduced ? 1 : frame / durationInFrames;
  const t = interpolate(u, [0.05, 0.8], [0, 1], {
    easing: Easing.bezier(0.16, 1, 0.3, 1),
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const c = look.palette;
  const f = Math.min(width * 0.08, height * 0.135);
  return (
    <AbsoluteFill
      style={{
        backgroundColor: tokens?.background ?? c.ground,
        color: tokens?.foreground ?? c.ink,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "Director SC, Microsoft YaHei, sans-serif",
        fontWeight: 720,
        fontSize: f,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: f * 0.12 }}>
        <span>分解</span>
        <div
          style={{
            width: f * (0.08 + 1.45 * t),
            height: f * 1.48,
            overflow: "hidden",
            background: tokens?.primary ?? c.accent,
            color: tokens?.["primary-foreground"] ?? c.ground,
            whiteSpace: "nowrap",
            textAlign: "center",
            lineHeight: "1.48em",
          }}
        >
          与
        </div>
        <span>重组</span>
      </div>
    </AbsoluteFill>
  );
}
registerRoot(() => (
  <Composition
    id="Film"
    component={Film}
    durationInFrames={90}
    width={1280}
    height={720}
    fps={30}
    defaultProps={{ look: { palette: { ground: "#15171E", ink: "#F5F7FD", accent: "#A6ABFF" } } }}
  />
));
