import 'package:file_selector/file_selector.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';

void main() => runApp(const Zari3atnaApp());

const _siteUrl = String.fromEnvironment('ZARI3ATNA_URL');

Uri? resolveSite(String configuredUrl, {required bool debug}) {
  final url = configuredUrl.isEmpty && debug
      ? 'http://localhost:8000'
      : configuredUrl;
  final uri = Uri.tryParse(url);
  if (uri == null || !uri.hasAuthority || uri.host.isEmpty || uri.userInfo.isNotEmpty) {
    return null;
  }
  if (uri.scheme == 'https') return uri;
  const loopback = {'localhost', '127.0.0.1', '10.0.2.2'};
  return debug && uri.scheme == 'http' && loopback.contains(uri.host) ? uri : null;
}

class Zari3atnaApp extends StatelessWidget {
  const Zari3atnaApp({super.key});

  @override
  Widget build(BuildContext context) {
    final site = resolveSite(_siteUrl, debug: kDebugMode);
    const supported = {TargetPlatform.android, TargetPlatform.iOS};
    return MaterialApp(
      title: 'ZARI3ATNA Lebanon',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF23543D)),
        scaffoldBackgroundColor: const Color(0xFFF8F7EF),
      ),
      home: site != null && !kIsWeb && supported.contains(defaultTargetPlatform)
          ? GardenWebView(site: site)
          : const Scaffold(
              body: SafeArea(
                child: Center(
                  child: Padding(
                    padding: EdgeInsets.all(24),
                    child: Text(
                      'Open ZARI3ATNA on Android or iOS with a configured site address.',
                      textAlign: TextAlign.center,
                    ),
                  ),
                ),
              ),
            ),
    );
  }
}

class GardenWebView extends StatefulWidget {
  const GardenWebView({super.key, required this.site});

  final Uri site;

  @override
  State<GardenWebView> createState() => _GardenWebViewState();
}

class _GardenWebViewState extends State<GardenWebView> {
  late final WebViewController _controller;
  late Uri _lastPage;
  bool _failed = false;
  int _progress = 0;

  @override
  void initState() {
    super.initState();
    _lastPage = widget.site.resolve('/account/');
    _controller = WebViewController()
      ..setBackgroundColor(const Color(0xFFF8F7EF))
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setNavigationDelegate(
        NavigationDelegate(
          onNavigationRequest: (request) {
            final uri = Uri.tryParse(request.url);
            if (uri == null ||
                !uri.hasAuthority ||
                (uri.scheme != 'https' && uri.scheme != 'http') ||
                uri.origin != widget.site.origin) {
              return NavigationDecision.prevent;
            }
            return NavigationDecision.navigate;
          },
          onPageStarted: (url) {
            if (!mounted) return;
            setState(() {
              _lastPage = Uri.parse(url);
              _failed = false;
              _progress = 0;
            });
          },
          onProgress: (progress) {
            if (mounted) setState(() => _progress = progress);
          },
          onWebResourceError: (error) {
            if (mounted && error.isForMainFrame == true) {
              setState(() => _failed = true);
            }
          },
        ),
      );
    final platform = _controller.platform;
    if (platform is AndroidWebViewController) {
      platform.setOnShowFileSelector(_selectFile);
    }
    _controller.loadRequest(_lastPage);
  }

  Future<List<String>> _selectFile(FileSelectorParams params) async {
    final extensions = <String>{};
    final mimeTypes = <String>{};
    for (final type in params.acceptTypes.expand((value) => value.split(','))) {
      final rule = type.trim();
      if (rule.startsWith('.')) {
        extensions.add(rule.substring(1));
      } else if (rule.contains('/')) {
        mimeTypes.add(rule);
      }
    }
    final filter = XTypeGroup(
      label: 'Uploads',
      extensions: extensions.toList(),
      mimeTypes: mimeTypes.toList(),
    );
    try {
      final file = await openFile(
        acceptedTypeGroups: [
          if (extensions.isNotEmpty || mimeTypes.isNotEmpty) filter,
        ],
      );
      if (file == null) return [];
      final uri = Uri.tryParse(file.path);
      return [uri?.scheme == 'content' ? file.path : Uri.file(file.path).toString()];
    } on PlatformException {
      return [];
    }
  }

  Future<void> _goBack() async {
    if (await _controller.canGoBack()) {
      await _controller.goBack();
    } else if (defaultTargetPlatform == TargetPlatform.android) {
      await SystemNavigator.pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    return PopScope(
      canPop: false,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) _goBack();
      },
      child: Scaffold(
        body: SafeArea(
          child: Stack(
            children: [
              Positioned.fill(child: WebViewWidget(controller: _controller)),
              if (_progress < 100 && !_failed)
                LinearProgressIndicator(value: _progress == 0 ? null : _progress / 100),
              if (_failed)
                Positioned.fill(
                  child: ColoredBox(
                    color: Theme.of(context).scaffoldBackgroundColor,
                    child: Center(
                      child: Padding(
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text('ZARI3ATNA Lebanon', style: Theme.of(context).textTheme.headlineSmall),
                            const SizedBox(height: 12),
                            const Text('Couldn’t connect to the garden. Check your connection and try again.', textAlign: TextAlign.center),
                            const SizedBox(height: 16),
                            FilledButton(onPressed: () => _controller.loadRequest(_lastPage), child: const Text('Retry')),
                          ],
                        ),
                      ),
                    ),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
