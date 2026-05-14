/** Логотип: шапочка + молния, градиент. Рядом — «MAX | Broadcast». */
export function AppBrand() {
  const gid = "appBrandGrad";
  return (
    <div className="app-brand">
      <svg className="app-brand__mark" viewBox="0 0 40 40" width="36" height="36" aria-hidden>
        <defs>
          <linearGradient id={gid} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#3B82F6" />
            <stop offset="100%" stopColor="#A78BFA" />
          </linearGradient>
        </defs>
        <g fill="none" stroke={`url(#${gid})`} strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
          <path d="M8 26h24l-2.5-5H10.5L8 26Z" />
          <path d="M10.5 21 20 9l9.5 12" />
          <path d="M14 21h12" />
        </g>
        <path
          fill={`url(#${gid})`}
          d="M22 11 17 20h4.2l-2.2 9 7-12h-4.5L26 11h-4Z"
          opacity="0.95"
        />
      </svg>
      <span className="app-brand__wordmark">
        <span className="app-brand__max">MAX</span>
        <span className="app-brand__sep" aria-hidden>
          |
        </span>
        <span className="app-brand__broadcast">Broadcast</span>
      </span>
    </div>
  );
}
