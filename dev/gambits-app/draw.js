// draw.js: draws one frame's drawing list (made by xgui.lua) on a canvas. No DOM here: the page and the tests share it.

export function unesc(s) {
  return s.replace(/\\(.)/g, (m, c) => (c === 'n' ? '\n' : c === 't' ? '\t' : c === 'r' ? '' : c));
}

export function esc(s) {
  return String(s).replace(/\\/g, '\\\\').replace(/\n/g, '\\n').replace(/\t/g, '\\t').replace(/\r/g, '');
}

// the width of each printable ASCII character as a part of the font size: xgui.lua lays text out with these
export function measure(ctx, family) {
  ctx.font = `100px ${family}`;
  const adv = [];
  for (let c = 32; c < 127; c++) adv.push((ctx.measureText(String.fromCharCode(c)).width / 100).toFixed(4));
  const other = (ctx.measureText('\u00e9\u00f8\u3042').width / 300).toFixed(4);
  return { adv: adv.join(','), advOther: other };
}

function roundRect(ctx, x, y, w, h, r) {
  r = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  if (r <= 0) {
    ctx.rect(x, y, w, h);
    return;
  }
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

// -> { inputs: [{id,x,y,w,h,flags,color,size,pad,text,clip}], cursor, clipboard }
export function draw(ctx, ops, family, opts = {}) {
  const out = { inputs: [], cursor: 'default', clipboard: null };
  const clips = [];
  for (const line of ops) {
    if (line.length < 2 || line[1] !== '\t') {
      if (line === ']' && clips.length) {
        clips.pop();
        ctx.restore();
      }
      continue;
    }
    const p = line.split('\t');
    const x = +p[1], y = +p[2];
    switch (p[0]) {
      case 'R':
        ctx.fillStyle = `rgba(${p[5]})`;
        roundRect(ctx, x, y, +p[3], +p[4], +p[6] || 0);
        ctx.fill();
        break;
      case 'B':
        ctx.strokeStyle = `rgba(${p[5]})`;
        ctx.lineWidth = 1;
        roundRect(ctx, x + 0.5, y + 0.5, +p[3] - 1, +p[4] - 1, +p[6] || 0);
        ctx.stroke();
        break;
      case 'T':
        ctx.fillStyle = `rgba(${p[3]})`;
        ctx.font = `${p[4]}px ${family}`;
        ctx.textBaseline = 'top';
        ctx.fillText(unesc(p[5]), x, y + +p[4] * 0.06);
        break;
      case 'L':
        ctx.strokeStyle = `rgba(${p[5]})`;
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(x, y);
        ctx.lineTo(+p[3], +p[4]);
        ctx.stroke();
        break;
      case 'A': {
        const s = +p[3], dir = +p[4];
        ctx.fillStyle = `rgba(${p[5]})`;
        ctx.beginPath();
        if (dir === 3) { ctx.moveTo(x - s, y - s * 0.6); ctx.lineTo(x + s, y - s * 0.6); ctx.lineTo(x, y + s * 0.8); }
        else if (dir === 2) { ctx.moveTo(x - s, y + s * 0.6); ctx.lineTo(x + s, y + s * 0.6); ctx.lineTo(x, y - s * 0.8); }
        else if (dir === 1) { ctx.moveTo(x - s * 0.6, y - s); ctx.lineTo(x - s * 0.6, y + s); ctx.lineTo(x + s * 0.8, y); }
        else { ctx.moveTo(x + s * 0.6, y - s); ctx.lineTo(x + s * 0.6, y + s); ctx.lineTo(x - s * 0.8, y); }
        ctx.closePath();
        ctx.fill();
        break;
      }
      case 'K': {
        const s = +p[3];
        ctx.strokeStyle = `rgba(${p[4]})`;
        ctx.lineWidth = Math.max(2, s / 8);
        ctx.lineCap = 'round';
        ctx.lineJoin = 'round';
        ctx.beginPath();
        ctx.moveTo(x + s * 0.22, y + s * 0.52);
        ctx.lineTo(x + s * 0.42, y + s * 0.72);
        ctx.lineTo(x + s * 0.78, y + s * 0.28);
        ctx.stroke();
        break;
      }
      case '[':
        ctx.save();
        ctx.beginPath();
        ctx.rect(x, y, +p[3], +p[4]);
        ctx.clip();
        {
          const top = clips[clips.length - 1];
          const c = { x, y, r: x + +p[3], b: y + +p[4] };
          clips.push(top ? { x: Math.max(c.x, top.x), y: Math.max(c.y, top.y), r: Math.min(c.r, top.r), b: Math.min(c.b, top.b) } : c);
        }
        break;
      case 'I': {
        const inp = { id: unesc(p[1]), x: +p[2], y: +p[3], w: +p[4], h: +p[5], flags: p[6], color: p[7], size: +p[8], pad: +p[9], text: unesc(p[10] || '') };
        const c = clips[clips.length - 1];
        inp.shown = !c || (inp.y >= c.y - 1 && inp.y + inp.h <= c.b + 1 && inp.x >= c.x - 1 && inp.x + inp.w <= c.r + 1);
        out.inputs.push(inp);
        if (opts.inputText || inp.flags.includes('h') || !inp.shown) {
          ctx.save();
          ctx.beginPath();
          ctx.rect(inp.x, inp.y, inp.w, inp.h);
          ctx.clip();
          ctx.fillStyle = `rgba(${inp.color})`;
          ctx.font = `${inp.size}px ${family}`;
          ctx.textBaseline = 'top';
          const lines = inp.text.split('\n');
          lines.forEach((t, i) => ctx.fillText(t, inp.x + inp.pad, inp.y + (inp.h > inp.size * 2.5 ? 3 : (inp.h - inp.size) / 2) + i * inp.size * 1.15 + inp.size * 0.06));
          ctx.restore();
        }
        break;
      }
      case 'M':
        out.cursor = p[1];
        break;
      case 'C':
        out.clipboard = unesc(p[1] || '');
        break;
      default:
        break;
    }
  }
  while (clips.length) {
    clips.pop();
    ctx.restore();
  }
  return out;
}
