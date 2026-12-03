from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import (
    DeviceAlertCount,
    DeviceAnalytics,
    DeviceTypeAnalytics,
    LatestAlert,
)


class SQLAlchemyAnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_device_analytics(self) -> DeviceAnalytics:
        summary_row = self.session.execute(
            select(
                func.count(DeviceRow.device_id),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0
                ),
            )
        ).one()

        type_rows = self.session.execute(
            select(
                DeviceRow.device_type,
                func.count(DeviceRow.device_id),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "online", 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((DeviceRow.status == "offline", 1), else_=0)), 0
                ),
            )
            .group_by(DeviceRow.device_type)
            .order_by(DeviceRow.device_type)
        ).all()
        type_counts = [
            DeviceTypeAnalytics(
                device_type=device_type,
                total_count=total_count,
                online_count=online_count,
                offline_count=offline_count,
            )
            for device_type, total_count, online_count, offline_count in type_rows
        ]

        alert_count = func.count(AlertRow.id)
        device_alert_rows = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
                alert_count,
            )
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
            )
            .order_by(DeviceRow.device_id)
        ).all()
        device_alert_counts = [
            DeviceAlertCount(
                device_id=device_id,
                name=name,
                device_type=device_type,
                status=status,
                alert_count=count,
            )
            for device_id, name, device_type, status, count in device_alert_rows
        ]

        repeated_rows = self.session.execute(
            select(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
                alert_count,
            )
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .group_by(
                DeviceRow.device_id,
                DeviceRow.name,
                DeviceRow.device_type,
                DeviceRow.status,
            )
            .having(alert_count > 1)
            .order_by(alert_count.desc(), DeviceRow.device_id)
        ).all()
        repeated_alert_devices = [
            DeviceAlertCount(
                device_id=device_id,
                name=name,
                device_type=device_type,
                status=status,
                alert_count=count,
            )
            for device_id, name, device_type, status, count in repeated_rows
        ]

        attention_device_count = self.session.scalar(
            select(func.count(func.distinct(DeviceRow.device_id)))
            .outerjoin(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .where(
                or_(
                    DeviceRow.status == "offline",
                    AlertRow.id.is_not(None),
                )
            )
        ) or 0
        offline_devices_with_alerts = self.session.scalar(
            select(func.count(func.distinct(DeviceRow.device_id)))
            .join(AlertRow, AlertRow.device_id == DeviceRow.device_id)
            .where(
                and_(
                    DeviceRow.status == "offline",
                    AlertRow.id.is_not(None),
                )
            )
        ) or 0

        latest_alerts = (
            select(
                AlertRow.device_id.label("device_id"),
                AlertRow.id.label("alert_id"),
                func.row_number()
                .over(
                    partition_by=AlertRow.device_id,
                    order_by=(AlertRow.timestamp.desc(), AlertRow.id.desc()),
                )
                .label("alert_rank"),
            )
            .subquery()
        )
        latest_rows = self.session.execute(
            select(
                AlertRow.id,
                AlertRow.device_id,
                DeviceRow.name,
                AlertRow.message,
                AlertRow.timestamp,
            )
            .join(
                latest_alerts,
                (AlertRow.id == latest_alerts.c.alert_id)
                & (AlertRow.device_id == latest_alerts.c.device_id),
            )
            .outerjoin(DeviceRow, DeviceRow.device_id == AlertRow.device_id)
            .where(latest_alerts.c.alert_rank == 1)
            .order_by(AlertRow.timestamp.desc(), AlertRow.id.desc())
        ).all()
        latest_alerts = [
            LatestAlert(
                alert_id=alert_id,
                device_id=device_id,
                device_name=device_name,
                message=message,
                timestamp=timestamp,
            )
            for alert_id, device_id, device_name, message, timestamp in latest_rows
        ]

        return DeviceAnalytics(
            total_devices=summary_row[0],
            online_count=summary_row[1],
            offline_count=summary_row[2],
            device_type_counts=type_counts,
            total_alerts=self.session.scalar(select(func.count(AlertRow.id))) or 0,
            repeated_alert_device_count=len(repeated_alert_devices),
            attention_device_count=attention_device_count,
            offline_devices_with_alerts=offline_devices_with_alerts,
            device_alert_counts=device_alert_counts,
            repeated_alert_devices=repeated_alert_devices,
            latest_alerts=latest_alerts,
        )
