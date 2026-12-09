import { Component, type ReactNode } from 'react'

interface Props {
  fallback: (error: Error) => ReactNode
  resetKey: unknown
  children: ReactNode
}

interface State {
  error: Error | null
  resetKey: unknown
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null, resetKey: this.props.resetKey }

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error }
  }

  static getDerivedStateFromProps(props: Props, state: State): Partial<State> | null {
    return props.resetKey !== state.resetKey ? { error: null, resetKey: props.resetKey } : null
  }

  render() {
    return this.state.error ? this.props.fallback(this.state.error) : this.props.children
  }
}
