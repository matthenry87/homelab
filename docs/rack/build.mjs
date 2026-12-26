#!/usr/bin/env node
// Draws the rack diagrams used in README.md. Run `node docs/rack/build.mjs` after editing.
// GitHub renders README images without scripts, so each wiring view is its own SVG, with
// the cables animated in CSS. 1U = 90 units, and y(u) is the top edge of rail unit u.
import {readFileSync, writeFileSync} from 'node:fs';
import {dirname, join} from 'node:path';
import {fileURLToPath} from 'node:url';
const here = dirname(fileURLToPath(import.meta.url));
// Barlow Semi Condensed 600 (SIL Open Font License), cut down to the characters used here.
// Embedded because an SVG shown as an image cannot load anything from outside itself.
const font = readFileSync(join(here, 'barlow-subset.woff2')).toString('base64');

const U=90,H=1330,y=u=>110+(12-u)*U;
const slots=[[12,1,'Patch panel + ½U blank','12 ports, 10 loaded'],[11,1,'TP-Link TL-SG108PE','PoE on ports 1–4, gateway on port 8'],[10,1,'UniFi gateway','White cable to switch port 8'],[9,1,'Vented blank','Air gap'],[8,1,'Spare tray','For the third server'],[7,1,'Second Lenovo','Planned: talos-worker1, jack 6, port 6'],[6,1,'Lenovo M920q','talos-m920q, on jack 5 and port 5'],[5,1,'Vented blank','Air gap'],[4,2,'Vented shelf','Bricks for the switch and both Lenovos'],[2,1,'Open','Clearance for the PDU’s outlet cords'],[1,1,'PDU','The gateway’s wall adapter plugs in here']];
const R=(x,y,w,h,f,r=0,e='')=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${f}" ${e}/>`,C=(x,y,r,f,e='')=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${f}" ${e}/>`,
T=(x,y,s,t,f='#d9d9de',a='start')=>`<text x="${x}" y="${y}" font-size="${s}" fill="${f}" text-anchor="${a}">${t}</text>`,
N=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('');
const screw=(x,y)=>C(x,y,8.5,'url(#sc)','stroke="#0a0a0c"')+`<path d="M${x-4} ${y}h8M${x} ${y-4}v8" stroke="#0b0b0d" stroke-width="2"/>`;
const plate=(u,f='url(#st)',h=U)=>R(116,y(u)+1.5,508,h-3,f,4,'stroke="#55565e" stroke-width="1.2"')+(h==U?[20,70]:[h/2]).map(d=>screw(132,y(u)+d)+screw(608,y(u)+d)).join('');
const jack=(x,y,on=1,led='')=>R(x,y,25,23,on?'#050506':'none',2,`stroke="${on?'#76777f':'#5c5d65'}" stroke-width="1.5"`)+(on?N(6,i=>R(x+5+i*2.7,y+3,1.4,7,'#d6a84a'))+R(x+8,y+17,9,6,'#26272b'):'')+(led?C(x+4,y-6,2.6,led):'');
const blank=u=>plate(u)+R(158,y(u)+12,424,66,'url(#hex)',3);
const tray=u=>`<path fill-rule="evenodd" d="M120 ${y(u)+1.5}h500a4 4 0 0 1 4 4v79a4 4 0 0 1-4 4h-500a4 4 0 0 1-4-4v-79a4 4 0 0 1 4-4zM185 ${y(u)+9}v72h370v-72z" fill="url(#st)" stroke="#55565e"/>`+[20,70].map(d=>screw(132,y(u)+d)+screw(608,y(u)+d)).join('');
const tiny=u=>{const t=y(u)+10.5;return tray(u)+R(189,t,362,69,'#1b1c20',4,'stroke="#4b4c54"')+R(194,t+4,352,61,'url(#mesh)',2)+R(194,t+26,182,39,'#141518',2)
+C(219,t+45,13,'#0a0a0c','stroke="#6d6e76" stroke-width="2"')+`<path d="M215 ${t+41}a6 6 0 1 0 8 0M219 ${t+37}v7" stroke="#f4f4f6" stroke-width="1.8" fill="none"/>`+C(240,t+36,2.8,'#fff','class="led"')
+[262,284].map(x=>C(x,t+46,5.5,'#050506','stroke="#8b8c94" stroke-width="2"')).join('')+R(301,t+41,22,9,'#050506',4.5,'stroke="#8b8c94" stroke-width="1.5"')+R(335,t+39,28,13,'#050506',1,'stroke="#8b8c94" stroke-width="1.5"')+R(338,t+45,22,4,'#3a76d8')
+R(378,t+26,19,43,'#e1142d',1)+`<text transform="translate(391.5 ${t+64}) rotate(-90)" font-size="11" fill="#fff">Lenovo</text>`+T(537,t+24,17,'ThinkCentre','#f0f0f3','end')};
const wire=(c,ps)=>ps.map(p=>`<path d="${p}" stroke="#0b0b0d" style="stroke-width:14"/><path d="${p}" stroke="${c}"/><path class="flow" d="${p}"/>`).join('');
const tag=(x,yy,t,c)=>{const w=t.length*14.5+26;return R(x-w/2,yy-23,w,42,c,5)+T(x,yy+8,29,t,'#101013','middle')};
const P='#ffc23d',NW='#69b7ff',G='#7fe3b4',L=166,Rr=574;
const art=`<defs>
<linearGradient id="st" x2="0" y2="1"><stop stop-color="#3a3b41"/><stop offset=".08" stop-color="#2b2c31"/><stop offset="1" stop-color="#1d1e22"/></linearGradient>
<linearGradient id="post"><stop stop-color="#17181b"/><stop offset=".25" stop-color="#383940"/><stop offset=".8" stop-color="#26272b"/><stop offset="1" stop-color="#121215"/></linearGradient>
<linearGradient id="wh" x2="0" y2="1"><stop stop-color="#fff"/><stop offset="1" stop-color="#cfd0d6"/></linearGradient>
<linearGradient id="ub"><stop stop-color="#303137"/><stop offset=".15" stop-color="#222327"/><stop offset="1" stop-color="#131316"/></linearGradient>
<radialGradient id="sc" cx=".35" cy=".3"><stop stop-color="#8d8e97"/><stop offset="1" stop-color="#303137"/></radialGradient>
<radialGradient id="sh"><stop stop-color="#000" stop-opacity=".5"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<pattern id="hex" width="18" height="16" patternUnits="userSpaceOnUse"><path d="M9 1l5 3v5l-5 3-5-3v-5zM0 9l5 3v4h-5zM18 9l-5 3v4h5z" fill="#08080a"/></pattern>
<pattern id="mesh" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#34353b"/><circle cx="2.5" cy="2.5" r="1.9" fill="#070709"/><circle cx="7" cy="7" r="1.9" fill="#070709"/></pattern>
<pattern id="slot" width="42" height="17" patternUnits="userSpaceOnUse"><path d="M8 13L30 4" stroke="#09090b" stroke-width="5" stroke-linecap="round"/></pattern></defs>
<ellipse cx="370" cy="1232" rx="340" ry="26" fill="url(#sh)"/><ellipse cx="808" cy="1232" rx="150" ry="22" fill="url(#sh)"/>
${R(796,515,74,112,'#f4f3f1',6,'stroke="#b5b1ae" stroke-width="2"')}${[540,585].map(q=>R(818,q,5,16,'#333',1)+R(842,q,5,16,'#333',1)+C(833,q+23,4,'#333')).join('')}
${R(148,105,444,1090,'#aaa5a2')}${[166,552].map(x=>R(x,105,22,1090,'#1a1b1e')+N(36,i=>R(x+7,118+i*30,8,10,'#aaa5a2',2))).join('')}
<path d="M160 70V48q0-16 16-16h26q16 0 16 16v22h-16V54q0-6-6-6h-14q-6 0-6 6v16zM522 70V48q0-16 16-16h26q16 0 16 16v22h-16V54q0-6-6-6h-14q-6 0-6 6v16z" fill="#26272b" stroke="#3b3c41"/>
${R(90,68,560,42,'url(#st)',5,'stroke="#3b3c41" stroke-width="1.5"')}${R(90,1190,560,30,'url(#st)',4,'stroke="#3b3c41" stroke-width="1.5"')}${[106,634].map(x=>C(x,88,6,'#0b0b0d','stroke="#65666e"')).join('')}
${[90,592].map(x=>R(x,108,58,1084,'url(#post)',0,'stroke="#3b3c41" stroke-width="1.5"')).join('')}${N(36,i=>[132,608].map(x=>C(x,125+i*30,4.5,'#050506','stroke="#5f6068"')).join(''))}
${plate(12,'url(#st)',45)}${N(12,i=>jack(160+i*35.6,y(12)+15,i<10)+T(172.5+i*35.6,y(12)+12,10,i+1,'#e8e8ec','middle'))}
${R(116,y(12)+46.5,508,42,'url(#st)',4,'stroke="#55565e" stroke-width="1.2"')}${screw(132,y(12)+67)}${screw(608,y(12)+67)}
${plate(11)}${R(180,y(11)+10,390,70,'#222328',4,'stroke="#5d5e67"')}${T(190,y(11)+26,15,'tp-link')}${T(560,y(11)+26,14,'TL-SG108PE','#d9d9de','end')}${N(8,i=>jack(231+i*34,y(11)+34,1)+C(231+i*34+4,y(11)+31,2.4,i<7?'#5ee38b':'#55565e')+T(243.5+i*34,y(11)+70,11,i+1,'#d9d9de','middle'))}<path d="M236 ${y(11)+73}v3h117v-3" stroke="#d9d9de" stroke-width="1.5" fill="none"/>${T(205,y(11)+72,12,'PoE','#d9d9de','middle')}
${plate(10)}${R(196,y(10)+13,328,64,'url(#wh)',12)}${R(338,y(10)+33,44,24,'#111318',11)}${T(214,y(10)+52,20,'UniFi gateway','#33343a')}
<path d="M481.5 ${y(11)+44}V${y(11)+82}C481 ${y(10)+26} 440 ${y(10)+26} 432 ${y(10)+13}" stroke="#8b8c94" stroke-width="8" fill="none" stroke-linecap="round"/><path d="M481.5 ${y(11)+44}V${y(11)+82}C481 ${y(10)+26} 440 ${y(10)+26} 432 ${y(10)+13}" stroke="#f6f6f8" stroke-width="6" fill="none" stroke-linecap="round"/>
${blank(9)}${tray(8)}${tiny(7)}${tiny(6)}${blank(5)}
${R(118,y(4)+8,30,162,'url(#st)',3)}${R(592,y(4)+8,30,162,'url(#st)',3)}${[30,150].map(d=>screw(132,y(4)+d)+screw(608,y(4)+d)).join('')}
<path d="M182 ${y(3)+22}H558L592 ${y(3)+66}H148z" fill="#2d2e33"/><path d="M182 ${y(3)+22}H558L592 ${y(3)+66}H148z" fill="url(#slot)"/>${R(148,y(3)+66,444,16,'url(#st)',2,'stroke="#55565e"')}
${[[250,'Switch'],[370,'M920q'],[490,'Lenovo 2']].map(([x,t])=>`<ellipse cx="${x}" cy="${y(3)+50}" rx="54" ry="7" fill="#0008"/>`+R(x-42,y(3)-36,84,86,'#17181b',8,'stroke="#5d5e67" stroke-width="1.5"')+R(x-34,y(3)-29,68,3,'#3b3c42',2)+T(x,y(3)+14,20,t,'#e3e3e8','middle')).join('')}
${[190,250,310,370,430,490].map(x=>`<path d="M${x} ${y(1)+6}v-24" stroke="#0a0a0c" stroke-width="12"/>`+R(x-17,y(2)+34,34,42,'#1c1d21',5,'stroke="#5d5e67" stroke-width="1.3"')).join('')}
${R(168,y(2)+6,44,38,'url(#wh)',6,'stroke="#b9bac2"')}
${plate(1,'#1a1b1f')}${T(166,y(1)+44,23,'ElecVoztile')}${T(166,y(1)+66,15,'Power distribution unit','#a9aab2')}${R(544,y(1)+22,30,46,'#8f1020',4,'stroke="#0a0a0c" stroke-width="3"')}${R(549,y(1)+27,20,17,'#ff4254',2)}
${R(335,24,150,44,'url(#wh)',8)}${N(4,i=>C(353+i*13,38,3,i<3?'#2fae62':'#a3a4ac'))}${T(465,55,20,'Modem','#33343a','end')}
${R(705,745,206,482,'url(#ub)',18,'stroke="#3b3c41" stroke-width="1.5"')}${R(720,765,176,104,'#0b0c0f',8,'stroke="#44454d"')}${R(732,777,152,54,'#0d2230',4)}${T(808,813,27,'100%','#a9e2ff','middle')}${N(4,i=>C(750+i*38,850,9,'#2b2c32','stroke="#7a7b84"'))}
${R(724,890,168,140,'#17181b',6,'stroke="#3d3e45"')}${R(724,1040,168,96,'#17181b',6,'stroke="#3d3e45"')}${T(808,1172,25,'CyberPower','#f0f0f3','middle')}${T(808,1198,18,'850VA','#b9bac2','middle')}
<g class="veil" fill="#0c0b0e"><rect x="90" y="68" width="560" height="1152" rx="5"/><rect x="705" y="745" width="206" height="482" rx="18"/></g>
<g class="wire power">${wire(P,[`M833 610V760`,`M720 ${y(1)+45}H600`,`M180 ${y(2)+25}H150V${y(10)+45}H200`,...[250,370,490].map(x=>`M${x} ${y(2)+40}V${y(3)+44}`),`M250 ${y(3)-30}V${y(4)+30}H174V${y(11)+60}H192`,`M370 ${y(3)-30}V${y(5)+30}H538V${y(6)+45}H500`,`M490 ${y(3)-30}V${y(5)+58}H574V${y(7)+45}H500`,`M430 ${y(2)+40}V${y(2)+14}H600V88H472V62`])}${tag(833,690,'Wall',P)}${tag(808,1090,'Battery outlet',P)}</g>
<g class="wire network">${wire(NW,[...[0,1,2,3].map(i=>`M${172.5+i*35.6} ${y(12)+15}V28`),...[0,1,2,3,4,5].map(i=>`M${172.5+i*35.6} ${y(12)+28}L${243.5+i*34} ${y(11)+46}`),`M315 ${y(12)+14}V88H602V${y(6)+45}H500`,`M350.5 ${y(12)+14}V104H574V${y(7)+45}H500`,`M481.5 ${y(11)+46}V${y(10)+28}`,`M478 46H628V${y(10)+45}H520`])}${tag(226,46,'House runs',NW)}${tag(660,46,'Internet in',NW)}</g>
<g class="wire signal">${wire(G,[`M724 940H670V${y(6)+45}H540`,`M200 ${y(6)+45}H150V${y(11)+80}H379.5V${y(11)+46}`,`M413.5 ${y(11)+46}V${y(11)+80}H574V${y(7)+45}H540`])}${tag(670,820,'USB',G)}${tag(216,y(9)+45,'Network',G)}</g>`;

const labels = slots.map(([u, n, a, b]) => `<path d="M-430 ${y(u)}H60" stroke="#aaa3a1" stroke-width="1.5"/>`
  + T(-430, y(u) + 35, 25, n > 1 ? `U${u}–${u - n + 1}` : `U${u}`, '#4b464a') + T(-345, y(u) + 36, 29, a, '#19171a') + T(-345, y(u) + 67, 23, b, '#4b464a')).join('');
const views = {
  front: 'Front view of the rack with each rail unit labelled',
  power: 'Power wiring, from the wall through the UPS and PDU to each device',
  network: 'Network wiring, from the modem and house runs to the switch and servers',
  signal: 'UPS shutdown signal, over USB to the M920q and through the switch to the second Lenovo',
};
for (const [view, title] of Object.entries(views)) {
  const drop = view === 'front' ? ['veil', 'wire [a-z]+'] : Object.keys(views).filter(v => v !== view).map(v => `wire ${v}`);
  const body = drop.reduce((s, c) => s.replace(new RegExp(`<g class="${c}"[^>]*>.*?</g>`, 'gs'), ''), art);
  const [x, w] = view === 'front' ? [-470, 1410] : [60, 880];
  writeFileSync(join(here, `${view}.svg`), `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${x} 0 ${w} 1290" role="img"><title>${title}</title>
<style>@font-face{font-family:Barlow;src:url(data:font/woff2;base64,${font}) format("woff2")}
text{font-family:Barlow,"Arial Narrow",sans-serif;font-weight:600}.veil{opacity:.62}
.wire path{fill:none;stroke-width:9;stroke-linecap:round;stroke-linejoin:round}
.wire .flow{stroke:#fff;stroke-width:3;stroke-dasharray:2 26;animation:f 1.1s linear infinite}
@keyframes f{to{stroke-dashoffset:-28}}@media(prefers-reduced-motion:reduce){.wire .flow{animation:none}}</style>
<clipPath id="card"><rect x="${x}" width="${w}" height="1290" rx="16"/></clipPath><g clip-path="url(#card)">
<rect x="${x}" width="${w}" height="1290" fill="#d8d4d1"/><rect x="${x}" y="1197" width="${w}" height="93" fill="#81786f"/>
${N(8, i => R(-400 + i * 190, 1197, 2, 93, '#6d655d'))}
${view === 'front' ? labels : ''}${body}</g></svg>\n`);
}
