from app.services.anomaly_detector import AnomalyDetector


def test_flags_invoice_far_above_route_average():
    detector = AnomalyDetector(z_threshold=2.5)
    result = detector.check(invoice_amount=50000, route_avg_amount=20000, route_std_amount=3000)
    assert result["is_anomalous"] is True
    assert result["z_score"] > 2.5


def test_does_not_flag_invoice_within_normal_range():
    detector = AnomalyDetector(z_threshold=2.5)
    result = detector.check(invoice_amount=21000, route_avg_amount=20000, route_std_amount=3000)
    assert result["is_anomalous"] is False


def test_handles_zero_std_gracefully():
    detector = AnomalyDetector()
    result = detector.check(invoice_amount=25000, route_avg_amount=20000, route_std_amount=0)
    assert isinstance(result["z_score"], float)
