import { useParams } from 'react-router'
import MessageBoard from '@/components/MessageBoard'

/**
 * `/listings/:listingId/board` (#105'teki ilan rotalarıyla aynı parametre adı). Pano ilan detay
 * sayfasına gömülüdür (bkz. ListingDetailPage); bu sayfa eski bağlantılar için durur.
 */
export default function MessageBoardPage() {
  const { listingId } = useParams()
  return (
    <div className="mx-auto w-full max-w-3xl py-12">
      <MessageBoard listingId={listingId!} />
    </div>
  )
}
