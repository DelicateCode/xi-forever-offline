import { open, shot } from './shot.mjs';
import { settle } from './rig.mjs';
const find = (page, text) => { for (const l of page.ops) { const p = l.split('\t'); if (p[0] === 'T' && p[5].includes(text)) return { x: +p[1] + 6, y: +p[2] + 5 }; } throw new Error('no text ' + text); };
const { page, server } = await open(1080, 640);
// open the Target drop-down
let at = find(page, 'Party member (first');
page.click(at.x, at.y); settle(page, server);
shot(page, 'combo.png');
// hover an entry (tooltip), then pick "Self"
at = find(page, 'Self'); page.mx = at.x; page.my = at.y; page.frame(); page.frame();
shot(page, 'tip.png');
page.click(at.x, at.y); settle(page, server);
at = find(page, 'Add rule'); page.click(at.x, at.y); settle(page, server);
shot(page, 'edited.png');
console.log('log', page.log.slice(0, 5));
// a phone
const ph = await open(390, 760, { touch: true });
shot(ph.page, 'phone.png', 2);
console.log('phone log', ph.page.log.slice(0, 5));
