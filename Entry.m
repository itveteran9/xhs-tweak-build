#import <UIKit/UIKit.h>
#import "Sources/XCAUI.h"
#import "Sources/XCARuntime.h"

static BOOL XCAIsHost(void) {
    return [NSBundle.mainBundle.bundleIdentifier isEqualToString:@"com.xingin.discover"];
}

__attribute__((constructor)) static void XCAEntry(void) {
    @autoreleasepool {
        if (!XCAIsHost()) return;
        dispatch_async(dispatch_get_main_queue(), ^{
            [[XCARuntime shared] install];
            [[XCAUI shared] install];
        });
    }
}
