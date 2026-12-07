import { useEffect, useState } from 'react'

import type { JoinRequest, JoinStatus } from '../api/joinRequests'
import { BanIcon, CheckCircleIcon, ClockIcon, CloseIcon } from './Icons'
import './JoinRequests.css'

const STATES = {
  pending: { label: 'Chờ duyệt', icon: ClockIcon },
  approved: { label: 'Đã duyệt', icon: CheckCircleIcon },
  rejected: { label: 'Bị từ chối', icon: CloseIcon },
  invalid: { label: 'Không còn hiệu lực', icon: BanIcon },
}

export function RequestStatus({ status }: { status: JoinStatus }) {
  const { label, icon: Icon } = STATES[status]
  return (
    <span className={'status-badge request-status--' + status}>
      <Icon className="status-badge__icon" />
      {label}
    </span>
  )
}

export function RequestContact({ request, serverTime, loadedAt, label }: {
  request: JoinRequest; serverTime: string; loadedAt: number; label?: string
}) {
  const until = loadedAt + Date.parse(request.post.start) - Date.parse(serverTime)
  if (!request.contact_phone || !Number.isFinite(until)) return null
  return <ExpiringPhone key={until} phone={request.contact_phone} until={until} label={label} />
}

function ExpiringPhone({ phone, until, label }: { phone: string; until: number; label?: string }) {
  const [expired, setExpired] = useState(() => Date.now() >= until)

  useEffect(() => {
    let timer: number
    function schedule() {
      timer = window.setTimeout(() => {
        if (Date.now() >= until) setExpired(true)
        else schedule()
      }, Math.max(0, Math.min(until - Date.now(), 2_147_483_647)))
    }
    schedule()
    return () => window.clearTimeout(timer)
  }, [until])

  return expired ? null : <span className="request-contact">{label && label + ' · '}{phone}</span>
}
