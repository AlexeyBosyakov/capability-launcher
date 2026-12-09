import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { createBrowserRouter, RouterProvider } from 'react-router'

import { ApiError } from './api/client'
import { Layout } from './components/Layout'
import { RouteError } from './components/RouteError'
import { CapabilityPage } from './pages/CapabilityPage'
import { CatalogPage } from './pages/CatalogPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { PublishPage } from './pages/PublishPage'
import { RunPage } from './pages/RunPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) => !(error instanceof ApiError && error.status < 500) && failureCount < 2,
      refetchOnWindowFocus: false,
    },
  },
})

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      {
        errorElement: <RouteError />,
        children: [
          { path: '/', element: <CatalogPage /> },
          { path: '/capabilities/new', element: <PublishPage /> },
          { path: '/capabilities/:capabilityId', element: <CapabilityPage /> },
          { path: '/capabilities/:capabilityId/edit', element: <PublishPage /> },
          { path: '/capabilities/:capabilityId/runs/:runId', element: <RunPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
])

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  )
}
