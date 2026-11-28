import { useTheme } from './ThemeProvider'

const LIGHT_MASCOT = '/mascot.png'
const DARK_MASCOT = '/src/assets/images/mascot_dark_1795860605194.jpg'

interface ThemeMascotProps {
  alt?: string
  className?: string
}

/**
 * Автоматично показва светлата или тъмната илюстрация на Майстор Ежко
 * с плавен преход и без бяла рамка в тъмен режим.
 */
export default function ThemeMascot({
  alt = 'Майстор Ежко разглежда счупена чаша',
  className = '',
}: ThemeMascotProps) {
  const { theme } = useTheme()
  const isDark = theme === 'dark'

  return (
    <div
      className={`relative overflow-hidden rounded-2xl border border-line bg-card transition-colors duration-300 ${className}`}
    >
      <img
        src={LIGHT_MASCOT}
        alt={isDark ? '' : alt}
        aria-hidden={isDark}
        referrerPolicy="no-referrer"
        className={`h-full w-full object-contain p-7 mix-blend-multiply transition-opacity duration-300 ${
          isDark ? 'pointer-events-none opacity-0' : 'opacity-100'
        }`}
      />
      <img
        src={DARK_MASCOT}
        alt={isDark ? alt : ''}
        aria-hidden={!isDark}
        referrerPolicy="no-referrer"
        className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-300 ${
          isDark ? 'opacity-100' : 'pointer-events-none opacity-0'
        }`}
      />
    </div>
  )
}
