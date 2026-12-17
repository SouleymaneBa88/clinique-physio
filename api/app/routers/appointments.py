from fastapi import APIRouter, Depends, status

from app.core.rate_limit import RateLimit
from app.routers.dependencies import CurrentActor, DbSession, require_role
from app.schemas.schedule import HeldAppointment, HoldRequest
from app.services import appointments, catalogue

# Une plage retenue bloque les autres patients : on limite ceux qui en retiendraient en boucle.
HOLD_LIMIT = RateLimit("hold", "10/minute", "300/minute")

router = APIRouter(
    prefix="/appointments",
    tags=["Patient"],
    dependencies=[Depends(require_role("patient"))],
)


@router.post(
    "/hold",
    summary="Retenir une plage pendant 10 minutes",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(HOLD_LIMIT)],
)
def hold(session: DbSession, actor: CurrentActor, request: HoldRequest) -> HeldAppointment:
    """La plage doit être libre selon /availability, au plus 60 jours à l'avance.

    Un nouveau patient commence par une évaluation initiale ; au plus 3 rendez-vous à
    venir à la fois. Le paiement du dépôt confirme ensuite le rendez-vous.
    """
    appointment = appointments.hold(
        session,
        actor,
        service=catalogue.get_service(session, request.service_id),
        therapist_id=request.therapist_id,
        start=request.start,
    )
    return HeldAppointment(
        id=appointment.id,
        start=appointment.during.lower,
        end=appointment.during.upper,
        status=appointment.status,
        hold_expires_at=appointment.hold_expires_at,
        therapist_id=appointment.therapist_id,
        service_id=appointment.service_id,
        price_cents=appointment.price_cents,
        deposit_cents=appointment.deposit_cents,
    )
