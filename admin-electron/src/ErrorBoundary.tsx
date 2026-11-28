import { Component } from 'react'
import type { ReactNode } from 'react'

/** Грешка при рисуване не оставя бял екран. */
export default class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="m-8 rounded-2xl border border-line bg-card p-8 text-center">
        <p className="text-base font-bold">Майстор Ежко се спъна.</p>
        <p className="mt-1 text-sm text-muted">Нещо в този екран не можа да се покаже.</p>
        <button type="button" onClick={() => this.setState({ failed: false })} className="mt-4 rounded-xl bg-sage px-4 py-2.5 text-sm font-semibold text-white">
          Опитай пак
        </button>
      </div>
    )
  }
}
