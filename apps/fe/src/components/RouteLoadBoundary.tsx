import { Component, type ReactNode } from 'react'
import { QueryError } from './QueryState'

export class RouteLoadBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  render() {
    return this.state.failed
      ? <QueryError message="화면을 불러오지 못했어요. 새로고침해 주세요." onRetry={() => window.location.reload()} />
      : this.props.children
  }
}
