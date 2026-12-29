#import <Cocoa/Cocoa.h>

@interface DummyAppDelegate : NSObject <NSApplicationDelegate>
@property (nonatomic, copy) NSString *gameTitle;
@property (nonatomic, strong) NSWindow *window;
@end

static DummyAppDelegate *gDummyDelegate = nil;

@implementation DummyAppDelegate
- (void)applicationDidFinishLaunching:(NSNotification *)notification {
    NSString *title = self.gameTitle.length > 0 ? self.gameTitle : @"GeForce NOW Game";
    NSRect frame = NSMakeRect(-32000, -32000, 1, 1);
    self.window = [[NSWindow alloc] initWithContentRect:frame
                                              styleMask:NSWindowStyleMaskBorderless
                                                backing:NSBackingStoreBuffered
                                                  defer:NO];
    [self.window setTitle:title];
    [self.window setAlphaValue:0.0];
    [self.window setIgnoresMouseEvents:YES];
    [self.window setCollectionBehavior:NSWindowCollectionBehaviorTransient | NSWindowCollectionBehaviorIgnoresCycle];
    [self.window orderBack:nil];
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
        [app setActivationPolicy:NSApplicationActivationPolicyAccessory];
        gDummyDelegate = [[DummyAppDelegate alloc] init];
        gDummyDelegate.gameTitle = title;
        [app setDelegate:gDummyDelegate];
        [app run];
    }
    return 0;
}
