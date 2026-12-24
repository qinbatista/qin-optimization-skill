// Layout-only macOS test. Render a synthetic, in-memory page without a window or shared browser data.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>

@interface SheetProbe : NSObject <WKNavigationDelegate>
@property BOOL finished;
@property BOOL passed;
@end

@implementation SheetProbe
- (void)webView:(WKWebView *)view didFinishNavigation:(WKNavigation *)navigation {
    NSString *measure =
        @"(() => {"
        "const sheet = document.getElementById('visual-results');"
        "const cards = [...sheet.querySelectorAll('.visual-card')];"
        "const box = el => el.getBoundingClientRect();"
        "const header = document.querySelector('header');"
        "const flow = [...header.querySelectorAll('#total svg, #total strong')];"
        "const search = document.getElementById('preview-query');"
        "const clean = !document.querySelector('#preview-scope, #images, #image-filters') && search.hidden;"
        "location.hash = 'library'; showPage();"
        "const platform = document.getElementById('platform');"
        "const fits = !search.hidden && box(search).width > 60 && header.scrollWidth <= header.clientWidth"
        " && box(search).right <= box(header).right && box(search).bottom <= box(header).bottom + 1"
        " && box(platform).width > 0 && (box(search).top >= box(platform).bottom || box(search).right <= box(platform).left);"
        "location.hash = 'plan'; showPage();"
        "return clean && fits && flow.length === 5 && flow[1].textContent === '70.77 MB'"
        " && flow[2].classList.contains('size-arrow') && flow[4].textContent === '22.63 MB'"
        " && header.scrollWidth <= header.clientWidth && flow.every((el,i) =>"
        "    box(el).width > 0 && (!i || box(flow[i-1]).right <= box(el).left))"
        " && cards.length === 36 && sheet.clientHeight > 0 && sheet.scrollHeight > sheet.clientHeight"
        " && sheet.scrollWidth <= sheet.clientWidth && cards.every(card => {"
        "   const strip = card.querySelector('.visual-strip');"
        "   const caption = card.querySelector('.visual-caption');"
        "   const title = caption.querySelector('strong');"
        "   return strip.clientHeight > 0 && caption.clientHeight > 0 && box(strip).bottom <= box(caption).top + 1"
        "     && box(caption).bottom <= box(card).bottom + 1 && title.scrollWidth <= title.clientWidth + 1"
        "     && [...strip.querySelectorAll('img')].every(img => getComputedStyle(img).objectFit === 'contain'"
        "       && box(img).height > 0 && box(img).bottom <= box(strip).bottom + 1);"
        " });"
        "})()";
    [view evaluateJavaScript:measure completionHandler:^(id result, NSError *error) {
        if (error) NSLog(@"%@", error.localizedDescription);
        self.passed = !error && [result boolValue];
        self.finished = YES;
    }];
}
@end

int main(int argc, const char **argv) {
    @autoreleasepool {
        if (argc != 4) return 2;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        WKWebViewConfiguration *config = [WKWebViewConfiguration new];
        config.websiteDataStore = [WKWebsiteDataStore nonPersistentDataStore];
        NSRect frame = NSMakeRect(0, 0, atoi(argv[2]), atoi(argv[3]));
        WKWebView *view = [[WKWebView alloc] initWithFrame:frame configuration:config];
        SheetProbe *probe = [SheetProbe new];
        view.navigationDelegate = probe;
        NSString *page = [NSString stringWithContentsOfFile:@(argv[1]) encoding:NSUTF8StringEncoding error:NULL];
        if (!page) return 2;
        [view loadHTMLString:page baseURL:nil];
        NSDate *end = [NSDate dateWithTimeIntervalSinceNow:12];
        while (!probe.finished && end.timeIntervalSinceNow > 0) {
            [[NSRunLoop currentRunLoop] runMode:NSDefaultRunLoopMode beforeDate:[NSDate dateWithTimeIntervalSinceNow:0.025]];
        }
        [view stopLoading];
        return probe.passed ? 0 : 1;
    }
}
