// 용접 아이콘(상단 바 로고와 같은 그림). 11-05: 로그인 카드 왼쪽에 크게 쓰려고 분리
type Props = { size?: number; className?: string }
export function WeldIcon({ size = 32, className }: Props) {
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 32 32"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 26h26v3H3z" />
      <rect x="12" y="6" width="8" height="6" rx="1.2" fill="var(--bg)" />
      <path d="M16 12v4l3 3M17.5 20.5l3-3M19 19l2 2M9 25v-3h7l3 3" />
      <g stroke="var(--hold-text)" strokeWidth="1.5">
        <path d="M23 18.5l1-1.5M24 21h2M22.5 23l1 1.5" />
      </g>
    </svg>
  )
}
