// Loads an image sequence: first frame first, then the rest six at a time.
// Phones get frames decoded at ~800px and every second frame (full-size frames get the tab killed on iOS).
export function loadSequence({ count, step = 1, width, path, onProgress }) {
  const frames = new Array(count);
  const idx = [];
  for (let i = 0; i < count; i += step) idx.push(i);
  let done = 0;
  const decode = async (blob) => {
    if ('createImageBitmap' in window) {
      try { return await createImageBitmap(blob, { resizeWidth: width, resizeQuality: 'high' }); } catch { /* fall through */ }
    }
    const img = new Image();
    img.src = URL.createObjectURL(blob);
    await img.decode();
    return img;
  };
  const load = async (i) => {
    try { frames[i] = await decode(await (await fetch(path(i))).blob()); } catch { /* a missing frame falls back to its neighbour */ }
    onProgress?.(++done / idx.length);
  };
  const ready = (async () => {
    await load(idx[0]);
    let k = 1;
    const worker = async () => { while (k < idx.length) await load(idx[k++]); };
    await Promise.all(Array.from({ length: 6 }, worker));
  })();
  // The nearest frame that has loaded; the caller draws it and labels what it drew.
  const nearest = (i) => {
    for (let d = 0; d < count; d++) {
      if (frames[i - d]) return i - d;
      if (frames[i + d]) return i + d;
    }
    return -1;
  };
  const get = (i) => frames[nearest(i)] ?? null;
  return { get, nearest, ready };
}

export function drawCover(ctx, img, W, H, zoom = 1) {
  const s = Math.max(W / img.width, H / img.height) * zoom;
  const w = img.width * s, h = img.height * s;
  ctx.drawImage(img, (W - w) / 2, (H - h) / 2, w, h);
}
