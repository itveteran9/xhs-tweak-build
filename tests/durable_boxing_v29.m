#import <Foundation/Foundation.h>

id probe_legacy_comparison(int disposition) {
    return @(disposition == 1);
}

id probe_canonical_comparison(int disposition) {
    return disposition == 1 ? @YES : @NO;
}
