import { Link } from 'react-router-dom'

export default function NotFoundPage() {
  return (
    <div className="flex min-h-full flex-col items-center justify-center px-4 text-center">
      <p className="title-3d text-7xl font-extrabold">404</p>
      <h1 className="mt-3 text-2xl font-semibold text-slate-900">Page not found</h1>
      <p className="mt-2 text-sm text-slate-500">The page you are looking for does not exist.</p>
      <Link
        to="/dashboard"
        className="btn-primary btn-3d mt-6 rounded-lg px-4 py-2 text-sm font-medium text-white"
      >
        Go to dashboard
      </Link>
    </div>
  )
}
