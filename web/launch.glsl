// Same clock and noise as the original loader. Cool the flames at hand-off.
vec3 launchFire(vec2 uv, float t) {
  float x = (uv.x - 0.5) * uAspect;
  float y = uv.y;
  float glow = exp(-2.6*length(vec2(x*.65,y-.1)));
  vec3 light = vec3(.18,.022,.003)*glow;
  if (y > .73) return light;
  vec2 p = vec2(x*9., y*4. - t*1.55);
  float sway = kbV(p*.65+vec2(3., t*.48))-.5;
  p.x += sway*(.5+6.*y);
  p.y += .85*kbV(p*1.7+5.);
  float flame = .52*kbV(p) + .27*kbV(p*2.23+12.) +
                .14*kbV(p*5.2+2.) + .07*kbV(p*11.7);
  float h = max(0., flame - y*1.38 - .11);
  light += vec3(1.6,.062,.002)*smoothstep(.0,.3,h)
         + vec3(2.,.63,.018)*smoothstep(.2,.52,h)
         + vec3(1.,1.1,.28)*smoothstep(.44,.72,h);
  // Small cinders rising through the darker air.
  vec2 cell = vec2((x+.014*sin(y*13.+t+x*31.))*26., y*15.-t*2.);
  vec2 seed = kbHash2(floor(cell));
  vec2 delta = (fract(cell)-.1-seed*.8)*vec2(1.,.86);
  light += vec3(2.,.46,.04)*exp(-dot(delta,delta)*480.)*
           smoothstep(.78,.97,seed.x)*(1.-smoothstep(.18,.73,y));
  return light;
}
