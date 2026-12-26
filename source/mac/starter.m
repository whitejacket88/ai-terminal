// The program in Claude Terminal.app. It is signed once and stays the same: updates go to ~/.local/share/claude-terminal/app.
// It asks boot.py what to start, and then becomes that program itself, so macOS sees one app with one name, icon and set of permissions.
#import <Cocoa/Cocoa.h>
#include <Python.h>

static NSTask *task(NSString *what, NSPipe *out, NSPipe *err) {
    NSString *r = NSBundle.mainBundle.resourcePath;
    NSTask *t = [NSTask new];
    t.executableURL = [NSURL fileURLWithPath:[r stringByAppendingPathComponent:@"python/bin/python3"]];
    t.arguments = @[ @"-I", @"-B", [r stringByAppendingPathComponent:@"boot.py"], what ];
    t.standardInput = NSFileHandle.fileHandleWithNullDevice;
    t.standardOutput = out ?: (id)NSFileHandle.fileHandleWithNullDevice;
    if (err) t.standardError = err;
    return t;
}

static NSArray<NSString *> *find(void) {
    NSPipe *out = [NSPipe pipe];
    NSTask *t = task(@"find", out, nil);
    if (![t launchAndReturnError:nil]) return nil;
    NSData *d = [out.fileHandleForReading readDataToEndOfFile];
    [t waitUntilExit];
    NSArray *a = [[[NSString alloc] initWithData:d encoding:NSUTF8StringEncoding] componentsSeparatedByString:@"\n"];
    return t.terminationStatus == 0 && a.count >= 2 ? a : nil;
}

static void failed(NSString *why) {
    NSAlert *a = [NSAlert new];
    a.messageText = @"Claude Terminal couldn't be set up";
    a.informativeText = why.length ? why : @"Try again. It needs the internet the first time.";
    [a runModal];
    exit(1);
}

// The first time: a small window while the modules are downloaded. Then the app opens again.
static void setUp(void) {
    [NSApplication sharedApplication];
    [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
    NSMenu *bar = [NSMenu new], *menu = [NSMenu new];
    NSMenuItem *item = [bar addItemWithTitle:@"" action:nil keyEquivalent:@""];
    [menu addItemWithTitle:@"Quit" action:@selector(terminate:) keyEquivalent:@"q"];
    item.submenu = menu;
    NSApp.mainMenu = bar;
    NSWindow *w = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, 420, 110) styleMask:NSWindowStyleMaskTitled backing:NSBackingStoreBuffered defer:NO];
    w.title = @"Claude Terminal";
    NSTextField *text = [NSTextField labelWithString:@"Setting up. This happens once and takes a few minutes."];
    text.frame = NSMakeRect(24, 62, 372, 20);
    NSProgressIndicator *p = [[NSProgressIndicator alloc] initWithFrame:NSMakeRect(24, 28, 372, 20)];
    p.indeterminate = YES;
    [p startAnimation:nil];
    [w.contentView addSubview:text];
    [w.contentView addSubview:p];
    [w center];
    [w makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
    NSPipe *err = [NSPipe pipe];
    NSTask *t = task(@"setup", nil, err);
    [NSNotificationCenter.defaultCenter addObserverForName:NSApplicationWillTerminateNotification object:nil queue:nil usingBlock:^(NSNotification *n) { if (t.running) [t terminate]; }];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{
        NSString *why = nil;
        BOOL ok = [t launchAndReturnError:nil];
        if (ok) {
            why = [[NSString alloc] initWithData:[err.fileHandleForReading readDataToEndOfFile] encoding:NSUTF8StringEncoding];
            [t waitUntilExit];
            ok = t.terminationStatus == 0;
        }
        dispatch_async(dispatch_get_main_queue(), ^{
            if (!ok || !find()) failed(why);
            [NSTask launchedTaskWithLaunchPath:@"/usr/bin/open" arguments:@[ @"-n", NSBundle.mainBundle.bundlePath ]];
            exit(0);
        });
    });
    [NSApp run];
    exit(0);
}

static int become(NSArray<NSString *> *what, int argc, char **argv) {
    PyPreConfig pre;
    PyPreConfig_InitPythonConfig(&pre);
    pre.utf8_mode = 1;
    PyStatus s = Py_PreInitialize(&pre);
    PyConfig c;
    PyConfig_InitPythonConfig(&c);
    c.parse_argv = 0;
    c.use_environment = 0;
    c.user_site_directory = 0;
    NSString *python = [what[0] stringByAppendingPathComponent:@"bin/python"];
    if (!PyStatus_Exception(s)) s = PyConfig_SetBytesString(&c, &c.program_name, python.fileSystemRepresentation);     // the modules of this version
    if (!PyStatus_Exception(s)) s = PyConfig_SetBytesString(&c, &c.run_filename, what[1].fileSystemRepresentation);
    argv[0] = strdup(what[1].fileSystemRepresentation);
    if (!PyStatus_Exception(s)) s = PyConfig_SetBytesArgv(&c, argc, argv);
    if (!PyStatus_Exception(s)) s = Py_InitializeFromConfig(&c);
    PyConfig_Clear(&c);
    if (PyStatus_Exception(s)) Py_ExitStatusException(s);
    return Py_RunMain();
}

int main(int argc, char **argv) {
    @autoreleasepool {
        BOOL quiet = NO;
        for (int i = 1; i < argc; i++) quiet |= !strcmp(argv[i], "--check");
        setenv("CT_APP", NSBundle.mainBundle.bundlePath.fileSystemRepresentation, 1);
        setenv("CT_FROM_DOCK", "1", 1);
        unsetenv("PYTHONHOME");
        unsetenv("PYTHONPATH");
        NSArray *what = find();
        if (!what && quiet) {
            NSTask *t = task(@"setup", nil, nil);
            if ([t launchAndReturnError:nil]) [t waitUntilExit];
            what = find();
        }
        if (what) return become(what, argc, argv);
        if (quiet) return 1;
        setUp();
    }
    return 0;
}
