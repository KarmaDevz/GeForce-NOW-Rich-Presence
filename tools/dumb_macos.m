#import <Cocoa/Cocoa.h>

@interface DummyAppDelegate : NSObject <NSApplicationDelegate>
@property (nonatomic, copy) NSString *gameTitle;
@property (nonatomic, strong) NSWindow *window;
@end

static DummyAppDelegate *gDummyDelegate = nil;

@implementation DummyAppDelegate
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    NSString *title = self.gameTitle.length > 0 ? self.gameTitle : @"GeForce NOW Game";
    NSRect frame = NSMakeRect(0, 0, 340, 110);
    NSWindowStyleMask style = NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable;
    self.window = [[NSWindow alloc] initWithContentRect:frame
                                              styleMask:style
                                                backing:NSBackingStoreBuffered
                                                  defer:NO];
    [self.window setTitle:title];
    [self.window center];

    NSTextField *label = [NSTextField labelWithString:[NSString stringWithFormat:@"%@\n(GeForce NOW Rich Presence / Discord Quest)", title]];
    label.alignment = NSTextAlignmentCenter;
    label.translatesAutoresizingMaskIntoConstraints = NO;
    [self.window.contentView addSubview:label];
    [NSLayoutConstraint activateConstraints:@[
        [label.centerXAnchor constraintEqualToAnchor:self.window.contentView.centerXAnchor],
        [label.centerYAnchor constraintEqualToAnchor:self.window.contentView.centerYAnchor],
        [label.widthAnchor constraintLessThanOrEqualToAnchor:self.window.contentView.widthAnchor constant:-20]
    ]];

    [self.window orderFront:nil];
}

- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender {
    return YES;
}
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        NSString *title = @"GeForce NOW Game";
        NSArray<NSString *> *args = [[NSProcessInfo processInfo] arguments];
        for (NSUInteger i = 1; i + 1 < args.count; i++) {
            if ([args[i] isEqualToString:@"--title"]) {
                title = args[i + 1];
                break;
            }
        }

        NSApplication *app = [NSApplication sharedApplication];
        [app setActivationPolicy:NSApplicationActivationPolicyRegular];
        gDummyDelegate = [[DummyAppDelegate alloc] init];
        gDummyDelegate.gameTitle = title;
        [app setDelegate:gDummyDelegate];
        [app run];
    }
    return 0;
}
