import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class ApiError implements Exception {
  const ApiError(this.status);
  final int status;
}

class FactoryEyeApi {
  FactoryEyeApi(this.origin);

  final Uri origin;
  final _client = HttpClient()..connectionTimeout = const Duration(seconds: 10);
  static const _storage = FlutterSecureStorage();
  static const _storageKey = 'factoryeye.refresh.v1';
  String? _access;
  String? _refresh;
  bool pendingLogout = false;

  void close() => _client.close(force: true);

  Future<Map<String, dynamic>> _request(
    String method,
    String path, {
    Map<String, String>? body,
    Map<String, String>? query,
  }) async {
    final uri = origin.replace(
      path: '/api/mobile$path',
      queryParameters: query,
    );
    final request = await _client.openUrl(method, uri);
    request.followRedirects = false;
    request.headers.set(HttpHeaders.acceptHeader, 'application/json');
    final access = _access;
    if (access != null) {
      request.headers.set(HttpHeaders.authorizationHeader, 'Bearer $access');
    }
    if (body != null) {
      final encoded = utf8.encode(jsonEncode(body));
      request.headers.contentType = ContentType.json;
      request.contentLength = encoded.length;
      request.add(encoded);
    }
    final response = await request.close().timeout(
      const Duration(seconds: 15),
      onTimeout: () {
        request.abort();
        throw TimeoutException('API response timed out');
      },
    );
    final bytes = <int>[];
    await for (final chunk in response.timeout(const Duration(seconds: 15))) {
      if (bytes.length + chunk.length > 65536) throw const ApiError(502);
      bytes.addAll(chunk);
    }
    if (response.statusCode == 204) return {};
    if (response.statusCode != 200) throw ApiError(response.statusCode);
    return jsonDecode(utf8.decode(bytes)) as Map<String, dynamic>;
  }

  Future<void> _save(String refresh, {required bool logout}) async {
    await _storage.write(
      key: _storageKey,
      value: jsonEncode({
        'refresh': refresh,
        'logout': logout,
        'origin': origin.toString(),
      }),
    );
    _refresh = refresh;
    pendingLogout = logout;
  }

  Future<void> _saveSession(Map<String, dynamic> data) async {
    final refresh = data['refresh_token'] as String;
    try {
      await _save(refresh, logout: false);
    } catch (_) {
      await _request('POST', '/auth/logout', body: {'refresh_token': refresh});
      rethrow;
    }
    _access = data['access_token'] as String;
  }

  Future<void> _forget() async {
    _access = null;
    await _storage.delete(key: _storageKey);
    _refresh = null;
    pendingLogout = false;
  }

  Future<bool> restoreSession() async {
    final value = await _storage.read(key: _storageKey);
    if (value == null) return false;
    final saved = jsonDecode(value) as Map<String, dynamic>;
    if (saved['origin'] != origin.toString()) {
      await _forget();
      return false;
    }
    _refresh = saved['refresh'] as String;
    pendingLogout = saved['logout'] == true;
    if (pendingLogout) {
      await logout();
      return false;
    }
    return _rotate();
  }

  Future<Map<String, dynamic>> login(Map<String, String> fields) async {
    if (pendingLogout) throw const ApiError(409);
    final data = await _request('POST', '/auth/login', body: fields);
    await _saveSession(data);
    return data;
  }

  Future<Map<String, dynamic>> post(String path, Map<String, String> body) async {
    if (_access == null || pendingLogout) throw const ApiError(401);
    try {
      return await _request('POST', path, body: body);
    } on ApiError catch (error) {
      if (error.status != 401 || !await _rotate()) rethrow;
      return _request('POST', path, body: body);
    }
  }

  Future<bool> _rotate() async {
    final refresh = _refresh;
    if (refresh == null || pendingLogout) return false;
    try {
      await _saveSession(
        await _request(
          'POST',
          '/auth/refresh',
          body: {'refresh_token': refresh},
        ),
      );
      return true;
    } on ApiError catch (error) {
      if (error.status != 401) rethrow;
      await _forget();
      return false;
    }
  }

  Future<Map<String, dynamic>> read(String path, {String? before}) async {
    if (_access == null || pendingLogout) throw const ApiError(401);
    final query = before == null ? null : {'before': before};
    try {
      return await _request('GET', path, query: query);
    } on ApiError catch (error) {
      if (error.status != 401 || !await _rotate()) rethrow;
      return _request('GET', path, query: query);
    }
  }

  Future<void> logout() async {
    _access = null;
    final refresh = _refresh;
    if (refresh != null) {
      pendingLogout = true;
      await _save(refresh, logout: true);
      await _request('POST', '/auth/logout', body: {'refresh_token': refresh});
    }
    await _forget();
  }
}
