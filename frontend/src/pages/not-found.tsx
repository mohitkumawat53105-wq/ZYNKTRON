import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'

export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center">
      <Card className="w-full max-w-md">
        <CardContent className="p-8 text-center">
          <div className="font-mono text-[11px] uppercase tracking-[0.3em] text-brand/70">404</div>
          <h1 className="mt-3 text-xl font-medium tracking-tight text-foreground">This route does not exist</h1>
          <p className="mt-2 text-[12.5px] leading-relaxed text-foreground/55">
            The page you requested is not part of the MavRoutiq dashboard.
          </p>
          <Button asChild className="mt-6">
            <Link to="/overview">Back to overview</Link>
          </Button>
        </CardContent>
      </Card>
    </div>
  )
}
