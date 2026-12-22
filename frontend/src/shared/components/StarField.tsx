import { useEffect, useRef } from "react";

import { paintStars } from "../utils/starfield";

const FIELD_WIDTH = 2400;
const FIELD_HEIGHT = 1500;

/** Decorative background: a star field painted once, plus an occasional CSS shooting star. */
export function StarField() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const context = canvasRef.current?.getContext("2d");
    if (context) {
      paintStars(context, FIELD_WIDTH, FIELD_HEIGHT);
    }
  }, []);

  return (
    <div className="star-field" aria-hidden="true">
      <canvas ref={canvasRef} width={FIELD_WIDTH} height={FIELD_HEIGHT} />
      <div className="meteor-path meteor-path-1">
        <div className="meteor" />
      </div>
      <div className="meteor-path meteor-path-2">
        <div className="meteor" />
      </div>
    </div>
  );
}
