import { makeServer, makePage, settle } from './rig.mjs';
import { draw, measure } from './draw.js';
import { createCanvas, GlobalFonts } from '@napi-rs/canvas';
import fs from 'fs';
export const FAMILY = process.env.XIFO_FONT || 'Verdana';
export async function open(w, h, opts = {}) {
  const m = measure(createCanvas(10, 10).getContext('2d'), FAMILY);
  const server = opts.server || await makeServer();
  const page = await makePage({ w, h, adv: m.adv, font: opts.font || 14, touch: opts.touch });
  settle(page, server);
  return { server, page };
}
export function shot(page, file, scale = 1) {
  const c = createCanvas(page.W * scale, page.H * scale);
  const ctx = c.getContext('2d');
  ctx.scale(scale, scale);
  const res = draw(ctx, page.ops, FAMILY, { inputText: true });
  fs.writeFileSync(file, c.toBuffer('image/png'));
  return res;
}
if (process.argv[1].endsWith('shot.mjs')) {
  console.log('fonts', GlobalFonts.families.map(f => f.family).slice(0, 12).join(', '));
  const { page } = await open(1080, 640);
  const res = shot(page, 'open.png');
  console.log('inputs', res.inputs.length, 'log', page.log.slice(0, 5));
}
