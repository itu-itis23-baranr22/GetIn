import { useParams } from 'react-router'
import MessageBoard from '@/components/MessageBoard'

/**
 * `/listings/:listingId/board` (#105'teki ilan rotalarıyla aynı parametre adı). İlan detay sayfası
 * gelince MessageBoard oraya da gömülebilir.
 */
export default function MessageBoardPage() {
  const { listingId } = useParams()
  return (
    <div className="mx-auto w-full max-w-3xl py-12">
      <MessageBoard listingId={listingId!} />
    </div>
  )
}
