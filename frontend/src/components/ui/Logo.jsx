export default function Logo({ size = 'md', floating = false }) {
  const sizes = { md: 'h-9 w-9 rounded-xl', lg: 'h-16 w-16 rounded-2xl' }
  const glyph = size === 'lg' ? 'h-9 w-9' : 'h-5 w-5'
  return (
    <span
      aria-hidden="true"
      style={floating ? { transformStyle: 'preserve-3d' } : undefined}
      className={`logo-3d inline-flex shrink-0 items-center justify-center ${sizes[size]} ${floating ? 'animate-float' : ''}`}
    >
      <svg viewBox="0 0 32 32" className={`${glyph} drop-shadow-[0_2px_2px_rgba(30,27,75,0.45)]`}>
        <path d="M7.5 24 16 7l8.5 17h-5l-3.5-7.2L12.5 24z" fill="#fff" />
      </svg>
    </span>
  )
}
