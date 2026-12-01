import pytest
from labbook.api.client import BookingClient, ApiError
from conftest import S, E


def test_client_complete_scenario(server):
    c = BookingClient(server)
    b = c.create_booking("microscope-1", "u1", S, E)
    assert b.status == "confirmed"
    assert c.get_booking("microscope-1", b.id) == b
    assert [x.id for x in c.list_bookings("microscope-1")] == [b.id]
    assert c.change_status("microscope-1", b.id, "cancelled").status == "cancelled"
    assert c.create_booking("microscope-1", "u2", S, E).status == "confirmed"      # слот вільний знову


def test_client_raises_api_error_with_code(server):
    c = BookingClient(server)
    c.create_booking("microscope-1", "u1", S, E)
    with pytest.raises(ApiError) as e:
        c.create_booking("microscope-1", "u2", S, E)
    assert (e.value.status, e.value.code) == (409, "booking_overlap")
    with pytest.raises(ApiError) as e:
        c.get_booking("microscope-1", "zzz")
    assert e.value.status == 404
