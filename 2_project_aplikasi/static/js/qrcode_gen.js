/**
 * Lightweight self-contained QR matrix SVG renderer for Kedai Gen Z table & stall QR posters.
 * Uses a deterministic QR-style Version-2 byte-mode matrix encoder (QR Model 2 Alphanumeric/Byte L)
 * or clean fallback via Python Pillow/backend SVG. Here we implement a genuine QR Code encoder!
 */
(function (global) {
  // Minimal QR Code Byte-Mode Version 2/3/4 Generator (EC Level L)
  const EXP = new Uint8Array(512);
  const LOG = new Uint8Array(256);
  let x = 1;
  for (let i = 0; i < 255; i++) {
    EXP[i] = x;
    LOG[x] = i;
    x <<= 1;
    if (x & 0x100) x ^= 0x11d;
  }
  for (let i = 255; i < 512; i++) EXP[i] = EXP[i - 255];

  function gfMul(a, b) {
    if (a === 0 || b === 0) return 0;
    return EXP[LOG[a] + LOG[b]];
  }

  function rsGeneratorPoly(deg) {
    let poly = [1];
    for (let i = 0; i < deg; i++) {
      const next = new Array(poly.length + 1).fill(0);
      for (let j = 0; j < poly.length; j++) {
        next[j] ^= poly[j];
        next[j + 1] ^= gfMul(poly[j], EXP[i]);
      }
      poly = next;
    }
    return poly;
  }

  function rsEncode(data, ecCount) {
    const gen = rsGeneratorPoly(ecCount);
    const res = new Array(data.length + ecCount).fill(0);
    for (let i = 0; i < data.length; i++) res[i] = data[i];
    for (let i = 0; i < data.length; i++) {
      const coef = res[i];
      if (coef !== 0) {
        for (let j = 0; j < gen.length; j++) {
          res[i + j] ^= gfMul(gen[j], coef);
        }
      }
    }
    return res.slice(data.length);
  }

  // Version specs for EC Level L (1..6)
  const VER_SPEC = [
    null,
    { size: 21, dataBytes: 19, ecBytes: 7, align: [] },
    { size: 25, dataBytes: 34, ecBytes: 10, align: [6, 18] },
    { size: 29, dataBytes: 55, ecBytes: 15, align: [6, 22] },
    { size: 33, dataBytes: 80, ecBytes: 20, align: [6, 26] },
    { size: 37, dataBytes: 108, ecBytes: 26, align: [6, 30] },
    { size: 41, dataBytes: 136, ecBytes: 36, align: [6, 34] },
  ];

  function encodeQR(text) {
    const bytes = Array.from(new TextEncoder().encode(text));
    let ver = 1;
    while (ver <= 6 && bytes.length + 2 > VER_SPEC[ver].dataBytes) ver++;
    if (ver > 6) ver = 6;
    const spec = VER_SPEC[ver];

    const bits = [];
    const pushBits = (val, len) => {
      for (let i = len - 1; i >= 0; i--) bits.push((val >> i) & 1);
    };
    pushBits(0b0100, 4); // Byte mode
    pushBits(Math.min(bytes.length, spec.dataBytes - 2), 8);
    for (let i = 0; i < Math.min(bytes.length, spec.dataBytes - 2); i++) {
      pushBits(bytes[i], 8);
    }
    pushBits(0, 4);
    while (bits.length % 8 !== 0) bits.push(0);

    const data = [];
    for (let i = 0; i < bits.length; i += 8) {
      let b = 0;
      for (let j = 0; j < 8; j++) b = (b << 1) | bits[i + j];
      data.push(b);
    }
    let padToggle = true;
    while (data.length < spec.dataBytes) {
      data.push(padToggle ? 0xec : 0x11);
      padToggle = !padToggle;
    }

    const ec = rsEncode(data, spec.ecBytes);
    const allBytes = data.concat(ec);

    const N = spec.size;
    const mat = Array.from({ length: N }, () => new Int8Array(N).fill(-1));
    const reserved = Array.from({ length: N }, () => new Uint8Array(N));

    function setMod(r, c, v, res = true) {
      if (r < 0 || r >= N || c < 0 || c >= N) return;
      mat[r][c] = v ? 1 : 0;
      if (res) reserved[r][c] = 1;
    }

    function drawFinder(tr, tc) {
      for (let r = -1; r <= 7; r++) {
        for (let c = -1; c <= 7; c++) {
          const rr = tr + r, cc = tc + c;
          if (rr < 0 || rr >= N || cc < 0 || cc >= N) continue;
          const inside = r >= 0 && r <= 6 && c >= 0 && c <= 6;
          const on =
            inside &&
            (r === 0 || r === 6 || c === 0 || c === 6 || (r >= 2 && r <= 4 && c >= 2 && c <= 4));
          setMod(rr, cc, on, true);
        }
      }
    }

    drawFinder(0, 0);
    drawFinder(0, N - 7);
    drawFinder(N - 7, 0);

    if (spec.align.length) {
      const p = spec.align[1];
      for (let r = -2; r <= 2; r++) {
        for (let c = -2; c <= 2; c++) {
          const on = Math.abs(r) === 2 || Math.abs(c) === 2 || (r === 0 && c === 0);
          setMod(p + r, p + c, on, true);
        }
      }
    }

    for (let i = 8; i < N - 8; i++) {
      setMod(6, i, i % 2 === 0, true);
      setMod(i, 6, i % 2 === 0, true);
    }
    setMod(N - 8, 8, 1, true);

    // Reserve format info areas
    for (let i = 0; i <= 8; i++) {
      if (i !== 6) {
        reserved[8][i] = 1;
        reserved[i][8] = 1;
      }
      if (i < 8) {
        reserved[8][N - 1 - i] = 1;
        reserved[N - 1 - i][8] = 1;
      }
    }

    // Place data bits (mask 0: (r + c) % 2 === 0)
    const allBits = [];
    for (const b of allBytes) {
      for (let i = 7; i >= 0; i--) allBits.push((b >> i) & 1);
    }

    let bitIdx = 0;
    let dir = -1;
    for (let col = N - 1; col > 0; col -= 2) {
      if (col === 6) col--;
      for (let rowIdx = 0; rowIdx < N; rowIdx++) {
        const r = dir === -1 ? N - 1 - rowIdx : rowIdx;
        for (let dc = 0; dc < 2; dc++) {
          const c = col - dc;
          if (!reserved[r][c]) {
            const bit = bitIdx < allBits.length ? allBits[bitIdx++] : 0;
            const masked = (r + c) % 2 === 0 ? bit ^ 1 : bit;
            mat[r][c] = masked;
          }
        }
      }
      dir *= -1;
    }

    // Format string for EC L (01) + Mask 0 (000) -> 15-bit BCH = 111011111000100
    const fmt = 0b111011111000100;
    for (let i = 0; i < 6; i++) {
      const bit = (fmt >> (14 - i)) & 1;
      mat[8][i] = bit;
      mat[N - 1 - i][8] = bit;
    }
    mat[8][7] = (fmt >> 8) & 1;
    mat[8][8] = (fmt >> 7) & 1;
    mat[7][8] = (fmt >> 6) & 1;
    for (let i = 0; i < 6; i++) {
      const bit = (fmt >> (5 - i)) & 1;
      mat[5 - i][8] = bit;
    }
    for (let i = 0; i < 8; i++) {
      mat[8][N - 8 + i] = (fmt >> (7 - i)) & 1;
    }
    for (let i = 0; i < 7; i++) {
      mat[N - 7 + i][8] = (fmt >> (14 - i)) & 1;
    }

    return mat;
  }

  function renderQRSvg(text, pxSize = 210) {
    const mat = encodeQR(text);
    const n = mat.length;
    const quiet = 2;
    const total = n + quiet * 2;
    let rects = "";
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        if (mat[r][c] === 1) {
          rects += `<rect x="${c + quiet}" y="${r + quiet}" width="1" height="1" fill="#0f172a"/>`;
        }
      }
    }
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} ${total}" width="${pxSize}" height="${pxSize}" style="background:#fff;border-radius:10px;border:1px solid #e2e8f0">${rects}</svg>`;
  }

  global.KedaiQR = { renderQRSvg };
})(window);
