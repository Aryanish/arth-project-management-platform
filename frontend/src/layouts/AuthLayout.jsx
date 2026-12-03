import { Outlet } from 'react-router-dom'
import Logo from '../components/ui/Logo'
import ThemeToggle from '../components/ui/ThemeToggle'

export default function AuthLayout() {
  return (
    <div className="relative isolate flex min-h-full flex-col items-center justify-center overflow-hidden px-4 py-12">
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10">
        <div className="animate-drift absolute -left-24 top-10 h-72 w-72 rounded-full bg-indigo-400/40 blur-3xl" />
        <div className="animate-drift absolute -right-16 bottom-10 h-80 w-80 rounded-full bg-violet-400/35 blur-3xl [animation-delay:-8s]" />
        <div className="animate-drift absolute left-1/2 top-1/3 h-56 w-56 rounded-full bg-sky-300/35 blur-3xl [animation-delay:-14s]" />
      </div>
      <ThemeToggle className="absolute right-4 top-4 z-10" />
      <div className="mb-8 flex flex-col items-center gap-4 [perspective:700px]">
        <Logo size="lg" floating />
        <span className="title-3d text-2xl font-bold tracking-tight">ARTH Projects</span>
      </div>
      <div className="glass-strong animate-rise w-full max-w-md rounded-3xl p-6 sm:p-8">
        <Outlet />
      </div>
    </div>
  )
}
