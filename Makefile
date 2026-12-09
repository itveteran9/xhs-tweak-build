ARCHS = arm64
TARGET = iphone:clang:16.5:12.0

include $(THEOS)/makefiles/common.mk

LIBRARY_NAME = XHSCommentAssistant
XHSCommentAssistant_FILES = Sources/XCAStore.m Sources/XCADurableInboxV33.m Sources/XCAClassificationV11.m Sources/XCACandidateQueue.m Sources/XCANavigation.m Sources/XCANoteResolver.m Sources/XCANativeCapture.m Sources/XCARouteCapture.m Sources/XCADependencyProbe.m Sources/XCACardCalibration.m Sources/XCASingleVerification.m Sources/XCAFreshFollowStateV33.m Sources/XCANativeTestQueueV33.m Sources/XCAArrivalIdentityV20.m Sources/XCASystemNotificationV21.m Sources/XCANetworkObservationV33.m Sources/XCAWorkflowV11.m Sources/XCAProbe.m Sources/XCAPayloadV9.m Sources/XCARuntime.m Sources/XCAUI.m Entry.m
XHSCommentAssistant_CFLAGS = -fobjc-arc -fblocks -Os -g0 -fvisibility=hidden -fstack-protector-strong \
    -Wno-deprecated-declarations -Wno-nullability-completeness -Wno-unguarded-availability-new
XHSCommentAssistant_FRAMEWORKS = UIKit Foundation CoreFoundation QuartzCore UserNotifications
XHSCommentAssistant_FILES += Sources/XCANativeChatPreparationV36.m Sources/XCAExecutionLedgerV36.m Sources/XCAProductionMentionsV36.m
XHSCommentAssistant_FILES += Sources/XCAActionSchedulerV41.m
XHSCommentAssistant_FILES += Sources/XCAReaderGuardV47.m
XHSCommentAssistant_FILES += Sources/XCAFullAuditV47.m
XHSCommentAssistant_FILES += Sources/XCATimingSettingsV48.m
XHSCommentAssistant_LIBRARIES = sqlite3
XHSCommentAssistant_INSTALL_PATH = /usr/local/lib
XHSCommentAssistant_CODESIGN_FLAGS = -S
XHSCommentAssistant_LDFLAGS += -Wl,-dead_strip -Wl,-x

include $(THEOS_MAKE_PATH)/library.mk
