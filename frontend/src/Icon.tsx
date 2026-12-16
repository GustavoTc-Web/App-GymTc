// A mesma grade e espessura em todos os controles. O nome acessível fica no controle.
const paths = {
  mail: 'M3 5h18v14H3zM3 6l9 7 9-7',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  eyeOff: 'M3 3l18 18M9 5.5C16 3 22 12 22 12l-2.5 3.5M5 8l-3 4s5 9 14 6M10 10a3 3 0 0 0 4 4',
  warning: 'M12 3 2 21h20L12 3zm0 6v5m0 3v.1',
  dumbbell: 'M2 12h2m0-3v6m3-9v12m0-6h10m0-6v12m3-9v6m0-3h2',
  layers: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  people: 'M15 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M8.5 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M16 3a4 4 0 0 1 0 8m2 4a4 4 0 0 1 4 4v2',
  add: 'M12 5v14M5 12h14',
  edit: 'm15 6 3 3M4 20l4-1L20 7l-3-3L5 16z',
  archive: 'M4 4h16v5H4zM6 9v11h12V9m-8 4h4',
  folder: 'M3 5h7l2 3h9v11H3zM8 13h8',
  delete: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13m-8 3v6m4-6v6',
  restore: 'M4 12a8 8 0 1 1 3 6m-3-2v-4h4',
  more: 'M12 5h.01M12 12h.01M12 19h.01',
  check: 'm5 12 4 4L19 6',
  next: 'm9 5 7 7-7 7',
  back: 'm15 5-7 7 7 7',
  down: 'm5 9 7 7 7-7',
  up: 'M12 20V4m-7 7 7-7 7 7',
  lower: 'M12 4v16m-7-7 7 7 7-7',
  left: 'M20 12H4m7-7-7 7 7 7',
  right: 'M4 12h16m-7-7 7 7-7 7',
  play: 'M6 4v16l14-8z',
  search: 'M10.5 18a7.5 7.5 0 1 0 0-15 7.5 7.5 0 0 0 0 15m5.5-2 5 5',
  invite: 'm10 14 4-4m-6 1-2 2a4.24 4.24 0 0 0 6 6l2-2m-4-10 2-2a4.24 4.24 0 0 1 6 6l-2 2',
  pulse: 'M2 12h5l3-9 4 18 3-9h5',
  calendar: 'M4 5h16v16H4zM8 3v4m8-4v4M4 10h16M8 14h1m3 0h1m3 0h.1M8 17h1m3 0h1',
  trend: 'm3 18 6-7 4 4 8-10m-7 0h7v7',
  shield: 'M12 3 4 6v5c0 5 4 8 8 10 4-2 8-5 8-10V6zM9 12l2 2 4-4',
  user: 'M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8',
}

export default function Icon({ name, size = 20 }: { name: keyof typeof paths; size?: number }) {
  return <svg className="icon" aria-hidden="true" focusable="false" width={size} height={size}
    viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={name === 'more' ? 4 : 1.85}
    strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}
