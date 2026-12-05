import 'package:material_ui/material_ui.dart';

import 'api.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final origin = Uri.tryParse(
    const String.fromEnvironment('FACTORYEYE_ORIGIN'),
  );
  final validOrigin =
      origin != null &&
      (origin.scheme == 'https' ||
          (origin.scheme == 'http' && origin.host == '127.0.0.1')) &&
      origin.host.isNotEmpty &&
      origin.userInfo.isEmpty &&
      (origin.path.isEmpty || origin.path == '/') &&
      !origin.hasQuery &&
      !origin.hasFragment;
  runApp(
    MaterialApp(
      title: 'FactoryEye AI',
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xff159b70)),
      ),
      home: validOrigin
          ? ReportReader(api: FactoryEyeApi(origin.replace(path: '')))
          : const Scaffold(
              body: Center(
                child: Text('Cần cấu hình FACTORYEYE_ORIGIN (HTTPS hoặc USB 127.0.0.1).'),
              ),
            ),
    ),
  );
}

class ReportReader extends StatefulWidget {
  const ReportReader({super.key, required this.api});
  final FactoryEyeApi api;

  @override
  State<ReportReader> createState() => _ReportReaderState();
}

class _ReportReaderState extends State<ReportReader> {
  final _form = GlobalKey<FormState>();
  final _pwForm = GlobalKey<FormState>();
  final _company = TextEditingController(text: 'default');
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _otp = TextEditingController();
  final _curPw = TextEditingController();
  final _newPw = TextEditingController();

  Map<String, dynamic>? _stats;
  Map<String, dynamic>? _user;
  List<Map<String, dynamic>> _reports = [];
  List<Map<String, dynamic>> _alerts = [];
  String? _message;
  bool _loggedIn = false;
  bool _busy = false;
  bool _obscurePw = true;
  int _tab = 0;
  String _lang = 'vi';

  String _tr(String vi, String en) => _lang == 'en' ? en : vi;

  @override
  void initState() {
    super.initState();
    _run(_restore);
  }

  @override
  void dispose() {
    for (final f in [_company, _username, _password, _otp, _curPw, _newPw]) {
      f.dispose();
    }
    widget.api.close();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await action();
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.status == 401) _loggedIn = false;
      _message = switch (e.status) {
        400 => _tr('Mật khẩu hiện tại sai hoặc mật khẩu mới chưa đủ mạnh.', 'Invalid current password or weak new password.'),
        401 => _tr('Thông tin đăng nhập / mã 2FA không hợp lệ.', 'Invalid credentials or 2FA code.'),
        429 => _tr('Quá nhiều yêu cầu. Vui lòng thử lại sau.', 'Too many requests. Please try again later.'),
        _ => _tr('Yêu cầu chưa hoàn tất (HTTP ${e.status}).', 'Request failed (HTTP ${e.status}).'),
      };
    } catch (_) {
      if (mounted) _message = _tr('Không kết nối được tới máy chủ FactoryEye AI.', 'Could not connect to FactoryEye AI server.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _restore() async {
    if (await widget.api.restoreSession()) {
      await _loadAll();
      if (mounted) _loggedIn = true;
    }
  }

  Future<void> _login() async {
    if (!_form.currentState!.validate()) return;
    final fields = {
      'company': _company.text.trim(),
      'username': _username.text.trim(),
      'password': _password.text,
      if (_otp.text.trim().isNotEmpty) 'otp': _otp.text.trim(),
    };
    _password.clear();
    _otp.clear();
    final res = await widget.api.login(fields);
    _user = res['user'] as Map<String, dynamic>?;
    await _loadAll();
    if (mounted) _loggedIn = true;
  }

  Future<void> _loadAll() async {
    final dash = await widget.api.read('/dashboard');
    final reps = await widget.api.read('/reports');
    final alts = await widget.api.read('/alerts');
    if (!mounted) return;
    _stats = dash['stats'] as Map<String, dynamic>?;
    _reports = (reps['items'] as List).cast<Map<String, dynamic>>();
    _alerts = (alts['items'] as List).cast<Map<String, dynamic>>();
  }

  Future<void> _changePassword() async {
    if (!_pwForm.currentState!.validate()) return;
    await widget.api.post('/change-password', {
      'current_password': _curPw.text,
      'new_password': _newPw.text,
    });
    _curPw.clear();
    _newPw.clear();
    _loggedIn = false;
    if (mounted) {
      _message = _tr('Đổi mật khẩu thành công. Vui lòng đăng nhập lại.', 'Password updated. Please sign in again.');
    }
  }

  Future<void> _logout() async {
    _loggedIn = false;
    _user = null;
    await widget.api.logout();
  }

  Widget _buildBody() {
    if (!_loggedIn) {
      return Form(
        key: _form,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              padding: const EdgeInsets.all(16),
              margin: const EdgeInsets.only(bottom: 16),
              decoration: BoxDecoration(
                color: const Color(0xff0d3b31),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('FactoryEye AI', style: TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold)),
                  const SizedBox(height: 4),
                  Text(_tr('Giám sát chất lượng & Bảo mật 2FA', 'Quality Monitoring & 2FA Security'), style: const TextStyle(color: Color(0xff5fe0b0), fontSize: 12)),
                ],
              ),
            ),
            TextFormField(controller: _company, decoration: InputDecoration(prefixIcon: const Icon(Icons.business), labelText: _tr('Mã doanh nghiệp', 'Company Code'))),
            const SizedBox(height: 10),
            TextFormField(controller: _username, decoration: InputDecoration(prefixIcon: const Icon(Icons.person), labelText: _tr('Tên đăng nhập', 'Username')), validator: (v) => (v == null || v.isEmpty) ? _tr('Nhập tên đăng nhập', 'Enter username') : null),
            const SizedBox(height: 10),
            TextFormField(
              controller: _password,
              obscureText: _obscurePw,
              decoration: InputDecoration(
                prefixIcon: const Icon(Icons.lock),
                labelText: _tr('Mật khẩu', 'Password'),
                suffixIcon: IconButton(
                  icon: Icon(_obscurePw ? Icons.visibility : Icons.visibility_off),
                  onPressed: () => setState(() => _obscurePw = !_obscurePw),
                ),
              ),
              validator: (v) => (v == null || v.isEmpty) ? _tr('Nhập mật khẩu', 'Enter password') : null,
            ),
            const SizedBox(height: 10),
            TextFormField(controller: _otp, keyboardType: TextInputType.number, maxLength: 6, decoration: InputDecoration(prefixIcon: const Icon(Icons.shield), labelText: _tr('Mã xác thực 2FA (nếu đã bật)', '2FA Code (if enabled)'), counterText: '')),
            const SizedBox(height: 16),
            FilledButton(onPressed: _busy ? null : () => _run(_login), child: Padding(padding: const EdgeInsets.symmetric(vertical: 12), child: Text(_tr('Đăng nhập', 'Sign In')))),
          ],
        ),
      );
    }

    if (_tab == 0) {
      final s = _stats ?? {};
      return Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Card(color: const Color(0xffeef4ff), child: ListTile(leading: const Icon(Icons.inventory_2, color: Color(0xff3b7ddd)), title: Text('${_tr('Tổng sản phẩm', 'Total Products')}: ${s['total_products'] ?? 0}', style: const TextStyle(fontWeight: FontWeight.bold)), subtitle: Text('${s['sessions_count'] ?? 0} ${_tr('phiên', 'sessions')} · ${_tr('Gần nhất', 'Last')}: ${s['last_time'] ?? '—'}'))),
          Card(color: const Color(0xffeafaf3), child: ListTile(leading: const Icon(Icons.check_circle, color: Color(0xff159b70)), title: Text('${_tr('Đạt chất lượng', 'Passed')}: ${s['total_good'] ?? 0} (${s['good_rate'] ?? 0}%)', style: const TextStyle(fontWeight: FontWeight.bold, color: Color(0xff159b70))), subtitle: Text(_tr('Sản phẩm tươi', 'Fresh products')))),
          Card(color: const Color(0xfffff0f0), child: ListTile(leading: const Icon(Icons.cancel, color: Color(0xffe04f4f)), title: Text('${_tr('Không đạt', 'Defective')}: ${s['total_bad'] ?? 0} (${s['bad_rate'] ?? 0}%)', style: const TextStyle(fontWeight: FontWeight.bold, color: Color(0xffe04f4f))), subtitle: Text('${_tr('Chưa rõ', 'Unknown')}: ${s['total_unknown'] ?? 0}'))),
        ],
      );
    }
    if (_tab == 1) {
      return Column(
        children: [
          for (final r in _reports)
            Card(child: ListTile(title: Text('${r['main_label']} (${r['status']})'), subtitle: Text('${r['time']} · ${_tr('SL', 'Qty')}: ${r['count']} · ${_tr('Tươi', 'Fresh')} ${r['good'] ?? 0} / ${_tr('Hỏng', 'Bad')} ${r['bad'] ?? 0}'))),
        ],
      );
    }
    if (_tab == 2) {
      return Column(
        children: [
          for (final a in _alerts)
            Card(child: ListTile(title: Text('${a['title']}'), subtitle: Text('${a['message']} (${a['created_at']})'))),
        ],
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Card(
          child: ListTile(
            leading: const Icon(Icons.account_circle, size: 36, color: Color(0xff159b70)),
            title: Text('${_user?['username'] ?? _username.text} (${_user?['company'] ?? _company.text})', style: const TextStyle(fontWeight: FontWeight.bold)),
            subtitle: Text('${_tr('Vai trò', 'Role')}: ${_user?['role'] ?? '—'} · 2FA: ${_user?['mfa_enabled'] == true ? _tr('Đang bật', 'Enabled') : _tr('Chưa bật', 'Disabled')}'),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Form(
              key: _pwForm,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(_tr('Đổi mật khẩu', 'Change Password'), style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                  const SizedBox(height: 8),
                  TextFormField(controller: _curPw, obscureText: true, decoration: InputDecoration(labelText: _tr('Mật khẩu hiện tại', 'Current Password')), validator: (v) => (v == null || v.isEmpty) ? _tr('Nhập mật khẩu hiện tại', 'Required') : null),
                  TextFormField(controller: _newPw, obscureText: true, decoration: InputDecoration(labelText: _tr('Mật khẩu mới (8+ ký tự, chữ & số)', 'New Password (8+ chars, letters & digits)')), validator: (v) => (v == null || v.length < 8) ? _tr('Tối thiểu 8 ký tự', 'Min 8 chars') : null),
                  const SizedBox(height: 12),
                  FilledButton(onPressed: _busy ? null : () => _run(_changePassword), child: Text(_tr('Lưu mật khẩu mới', 'Save New Password'))),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        OutlinedButton.icon(onPressed: _busy ? null : () => _run(_logout), icon: const Icon(Icons.logout), label: Text(_tr('Đăng xuất', 'Sign Out'))),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('FactoryEye AI'),
        actions: [
          TextButton(
            onPressed: () => setState(() => _lang = _lang == 'vi' ? 'en' : 'vi'),
            child: Text(_lang == 'vi' ? 'EN' : 'VI', style: const TextStyle(fontWeight: FontWeight.bold)),
          ),
          if (_loggedIn) IconButton(onPressed: _busy ? null : () => _run(_loadAll), icon: const Icon(Icons.refresh)),
          if (_loggedIn) IconButton(onPressed: _busy ? null : () => _run(_logout), icon: const Icon(Icons.logout)),
        ],
      ),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            if (_busy) const LinearProgressIndicator(),
            if (_message != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_message!, style: const TextStyle(color: Colors.red))),
            _buildBody(),
          ],
        ),
      ),
      bottomNavigationBar: _loggedIn
          ? NavigationBar(
              selectedIndex: _tab,
              onDestinationSelected: (i) => setState(() => _tab = i),
              destinations: [
                NavigationDestination(icon: const Icon(Icons.dashboard), label: _tr('Tổng quan', 'Overview')),
                NavigationDestination(icon: const Icon(Icons.assignment), label: _tr('Báo cáo', 'Reports')),
                NavigationDestination(icon: const Icon(Icons.notifications), label: _tr('Cảnh báo', 'Alerts')),
                NavigationDestination(icon: const Icon(Icons.person), label: _tr('Tài khoản', 'Account')),
              ],
            )
          : null,
    );
  }
}
