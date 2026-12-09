#include "../Sources/XCALightIntakePolicyV33.h"
#include <assert.h>

int main(void) {
    assert(XCALightIntakeScenarioV33(true, "backend_arrival_headless_read"));
    assert(!XCALightIntakeScenarioV33(false, "backend_arrival_headless_read"));
    assert(!XCALightIntakeScenarioV33(true, "manual_native_chain_capture"));
    assert(!XCALightIntakeScenarioV33(true, "backend_arrival_list_calibration"));
    assert(!XCALightIntakeScenarioV33(true, 0));
    assert(XCALightIntakeRouteV33("GET", "/api/sns/v3/message/you/mentions"));
    assert(XCALightIntakeRouteV33("GET", "/api/sns/v2/message/you/mentions"));
    assert(!XCALightIntakeRouteV33("POST", "/api/sns/v3/message/you/mentions"));
    assert(!XCALightIntakeRouteV33("GET", "/api/sns/v3/message/you/mentions_extra"));
    assert(!XCALightIntakeRouteV33("GET", "/api/sns/v3/homefeed"));
    assert(!XCALightIntakeRouteV33(0, 0));
    assert(!XCALightIntakeDiagnosticV33("media_context_observed"));
    assert(!XCALightIntakeDiagnosticV33("note_owner_observed"));
    assert(!XCALightIntakeDiagnosticV33("probe_snapshot"));
    assert(!XCALightIntakeDiagnosticV33("ingress_payload_shape"));
    assert(XCALightIntakeDiagnosticV33("arrival_payload_decoded"));
    assert(XCALightIntakeDiagnosticV33("backend_headless_read_response"));
    assert(XCALightIntakeDiagnosticV33("durable_mentions_write_failed_v28"));
    assert(XCALightIntakeDiagnosticV33("message_ack_observed"));
    assert(XCALightIntakeDiagnosticV33("message_failure_observed"));
    return 0;
}
