#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
int main(int argc, const char **argv) {
 @autoreleasepool {
    if (argc < 3) return 2;
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
    WKWebViewConfiguration *config = [WKWebViewConfiguration new];
    config.websiteDataStore = [WKWebsiteDataStore nonPersistentDataStore];
    config.preferences.inactiveSchedulingPolicy = WKInactiveSchedulingPolicyNone;
    NSRect frame = NSMakeRect(0,0,argc>3?atoi(argv[3]):1280,argc>4?atoi(argv[4]):720);
    WKWebView *view = [[WKWebView alloc] initWithFrame:frame configuration:config];
    [view loadRequest:[NSURLRequest requestWithURL:[NSURL URLWithString:@(argv[1])]]];
    NSDate *end = [NSDate dateWithTimeIntervalSinceNow:atof(argv[2])];
    __block BOOL finished=NO;
    __block BOOL checking=NO;
    while (!finished && end.timeIntervalSinceNow>0) {
        [[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:0.4]];
        if (checking) continue;
        checking=YES;
        [view evaluateJavaScript:@"window.done||''" completionHandler:^(id result,NSError *error){
           checking=NO;
           if ([result isKindOfClass:[NSString class]] && [result length]) {
              puts([result UTF8String]); finished=YES;
           }
        }];
    }
    [view stopLoading];
    return finished?0:1;
 }
}
