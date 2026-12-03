import pytest
from pydantic import ValidationError

from app.models import DeviceCreate
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def service_and_repository() -> tuple[DeviceService, InMemoryDeviceRepository]:
    repository = InMemoryDeviceRepository()
    return DeviceService(repository), repository


def make_device(device_id: str = "router-01", status: str = "online") -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name="Main router",
        device_type="router",
        ip_address="192.168.1.10",
        status=status,
    )


@pytest.mark.parametrize("name", ["", " ", "\t\n"])
def test_device_name_must_not_be_blank(name: str) -> None:
    with pytest.raises(ValidationError):
        DeviceCreate(
            device_id="router-01",
            name=name,
            device_type="router",
            ip_address="192.168.1.10",
        )


def test_registration(service_and_repository) -> None:
    service, _ = service_and_repository

    device = service.register(make_device())

    assert device.device_id == "router-01"
    assert device.status == "online"
    assert service.get("router-01") == device
    assert service.list() == [device]


def test_list_search_matches_device_id_name_and_ip_case_insensitively(service_and_repository) -> None:
    service, _ = service_and_repository
    service.register(make_device("RTR-01"))
    service.register(
        DeviceCreate(
            device_id="switch-01",
            name="Core switch",
            device_type="switch",
            ip_address="10.0.10.1",
            status="offline",
        )
    )

    assert [device.device_id for device in service.list(search="CORE")] == ["switch-01"]
    assert [device.device_id for device in service.list(search="10.0.10")] == ["switch-01"]
    assert [device.device_id for device in service.list(search="rtr-01")] == ["RTR-01"]
    assert service.list(search="not-found") == []


def test_list_combines_filters_and_preserves_order_and_offset(service_and_repository) -> None:
    service, _ = service_and_repository
    service.register(make_device("router-01", "online"))
    service.register(
        DeviceCreate(
            device_id="switch-01",
            name="Core switch",
            device_type="switch",
            ip_address="10.0.10.1",
            status="offline",
        )
    )
    service.register(make_device("router-02", "online"))
    service.register(make_device("router-03", "offline"))
    service.register(
        DeviceCreate(
            device_id="server-01",
            name="Metrics server",
            device_type="server",
            ip_address="10.0.20.1",
            status="online",
        )
    )

    assert [
        device.device_id
        for device in service.list(status="online", device_type="router")
    ] == ["router-01", "router-02"]
    assert [device.device_id for device in service.list(status="offline")] == [
        "switch-01",
        "router-03",
    ]
    assert [device.device_id for device in service.list(device_type="router")] == [
        "router-01",
        "router-02",
        "router-03",
    ]
    assert [device.device_id for device in service.list(device_type="switch")] == [
        "switch-01"
    ]
    assert [device.device_id for device in service.list(device_type="server")] == [
        "server-01"
    ]
    assert [device.device_id for device in service.list(limit=2, offset=1)] == [
        "switch-01",
        "router-02",
    ]
    assert service.list(offset=20) == []
    assert service.list(limit=0) == []


def test_empty_device_summary(service_and_repository) -> None:
    service, _ = service_and_repository

    summary = service.get_device_summary()

    assert summary.total_devices == 0
    assert summary.online_count == 0
    assert summary.offline_count == 0
    assert summary.device_types == []


def test_device_summary_counts_statuses_and_sorts_unique_device_types(service_and_repository) -> None:
    service, _ = service_and_repository
    service.register(make_device("router-01", "online"))
    service.register(
        DeviceCreate(
            device_id="switch-01",
            name="Core switch",
            device_type="switch",
            ip_address="192.168.1.11",
            status="offline",
        )
    )
    service.register(
        DeviceCreate(
            device_id="router-02",
            name="Backup router",
            device_type="router",
            ip_address="192.168.1.12",
            status="offline",
        )
    )

    summary = service.get_device_summary()

    assert summary.total_devices == 3
    assert summary.online_count == 1
    assert summary.offline_count == 2
    assert summary.device_types == ["router", "switch"]


def test_duplicate_registration_raises_device_already_exists(service_and_repository) -> None:
    service, _ = service_and_repository
    service.register(make_device())

    with pytest.raises(DeviceAlreadyExistsError):
        service.register(make_device())


def test_get_missing_device_raises_device_not_found(service_and_repository) -> None:
    service, _ = service_and_repository

    with pytest.raises(DeviceNotFoundError):
        service.get("missing-device")


def test_updating_missing_device_raises_device_not_found(service_and_repository) -> None:
    service, _ = service_and_repository

    with pytest.raises(DeviceNotFoundError):
        service.update_status("missing-device", "offline")


def test_initial_offline_registration_does_not_create_alert(service_and_repository) -> None:
    service, repository = service_and_repository

    service.register(make_device(status="offline"))

    assert repository.list_alerts() == []


def test_online_to_offline_creates_one_alert(service_and_repository) -> None:
    service, repository = service_and_repository
    service.register(make_device())

    updated_device = service.update_status("router-01", "offline")

    alerts = repository.list_alerts()
    assert updated_device.status == "offline"
    assert len(alerts) == 1
    assert alerts[0].device_id == "router-01"
    assert "went offline" in alerts[0].message
    assert alerts[0].timestamp.utcoffset().total_seconds() == 0


def test_repeated_offline_update_does_not_create_another_alert(service_and_repository) -> None:
    service, repository = service_and_repository
    service.register(make_device())
    service.update_status("router-01", "offline")

    service.update_status("router-01", "offline")

    assert len(repository.list_alerts()) == 1
