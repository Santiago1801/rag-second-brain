const STAR_SEED = 11;
const STAR_COUNT = 1500;
const BRIGHT_STAR_THRESHOLD = 0.985;

/** Mulberry32: a tiny seeded generator, so the sky looks the same on every load. */
export function createSeededRandom(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mixed = Math.imul(state ^ (state >>> 15), 1 | state);
    mixed = (mixed + Math.imul(mixed ^ (mixed >>> 7), 61 | mixed)) ^ mixed;
    return ((mixed ^ (mixed >>> 14)) >>> 0) / 4294967296;
  };
}

function pickStarColor(value: number): string {
  if (value < 0.12) {
    return "255, 226, 190";
  }
  return value < 0.4 ? "190, 210, 255" : "240, 244, 255";
}

export function paintStars(
  context: CanvasRenderingContext2D,
  width: number,
  height: number,
): void {
  const random = createSeededRandom(STAR_SEED);
  context.clearRect(0, 0, width, height);

  for (let index = 0; index < STAR_COUNT; index += 1) {
    const x = random() * width;
    const y = random() * height;
    const brightness = random();
    const color = pickStarColor(random());
    const isBright = brightness > BRIGHT_STAR_THRESHOLD;
    const radius = isBright ? 1.7 + random() * 0.8 : 0.45 + brightness ** 3 * 1.1;

    if (isBright) {
      const glowRadius = radius * 6;
      const glow = context.createRadialGradient(x, y, 0, x, y, glowRadius);
      glow.addColorStop(0, `rgba(${color}, 0.28)`);
      glow.addColorStop(1, `rgba(${color}, 0)`);
      context.fillStyle = glow;
      context.fillRect(x - glowRadius, y - glowRadius, glowRadius * 2, glowRadius * 2);
    }

    context.fillStyle = `rgba(${color}, ${isBright ? 0.95 : 0.22 + brightness * 0.55})`;
    context.beginPath();
    context.arc(x, y, radius, 0, 2 * Math.PI);
    context.fill();
  }
}
