import { LocateFixed, Moon, Sun } from 'lucide-react'
import SearchBox from './SearchBox'

const iconButton = 'grid size-10 shrink-0 place-items-center rounded-full border border-line bg-card hover:bg-soft'

function Navbar({ theme, onToggleTheme, onPick, onLocate, locating }) {
  const themeLabel = theme === 'dark' ? 'Use light mode' : 'Use dark mode'
  const locateLabel = locating ? 'Finding your location' : 'Use my location'
  return (
    <header className="flex flex-wrap items-center gap-x-2 gap-y-2 pt-3 sm:flex-nowrap">
      <span className="mr-auto text-xl font-extrabold tracking-tight sm:mr-6">
        Väder<span className="text-accent">AI</span>
      </span>
      <div className="order-last w-full sm:order-none sm:mr-auto sm:max-w-md">
        <SearchBox onPick={onPick} />
      </div>
      <button onClick={onLocate} disabled={locating} aria-label={locateLabel} title={locateLabel} className={iconButton}>
        <LocateFixed size={18} className={locating ? 'animate-pulse text-accent' : ''} />
      </button>
      <button onClick={onToggleTheme} aria-label={themeLabel} title={themeLabel} className={iconButton}>
        {theme === 'dark' ? <Sun size={18} /> : <Moon size={18} />}
      </button>
    </header>
  )
}

export default Navbar
