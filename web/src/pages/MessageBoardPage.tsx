import { useParams } from 'react-router'
import MessageBoard from '@/components/MessageBoard'

/** `/listings/:id/board`. İlan detay sayfası gelince MessageBoard oraya da gömülebilir. */
export default function MessageBoardPage() {
  const { id } = useParams()
  return (
    <div className="mx-auto w-full max-w-3xl py-12">
      <MessageBoard listingId={id!} />
    </div>
  )
}
