import 'package:flutter/material.dart';

class ArsoftColors {
  static const navyDeep = Color(0xFF03152E);
  static const navySurface = Color(0xFF091E3A);
  static const navyElevated = Color(0xFF0F294A);
  static const electricBlue = Color(0xFF0080FF);
  static const iceBackground = Color(0xFFF4F7FB);
  static const slateBorder = Color(0xFF1E3A5F);

  static BoxDecoration fondoDegradado(BuildContext context, Color acento) {
    final esOscuro = Theme.of(context).brightness == Brightness.dark;
    return BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topRight,
        end: Alignment.bottomLeft,
        stops: const [0.30, 1.0],
        colors: esOscuro
            ? [
                navyDeep,
                Color.alphaBlend(acento.withValues(alpha: 0.28), navyDeep),
              ]
            : [
                Colors.white,
                Color.alphaBlend(acento.withValues(alpha: 0.24), iceBackground),
              ],
      ),
    );
  }
}

class LogoAveria extends StatelessWidget {
  const LogoAveria({super.key, this.size = 64, this.borderRadius = 16})
    : _completo = false;

  const LogoAveria.completo({super.key})
    : size = 180,
      borderRadius = 0,
      _completo = true;

  final double size;
  final double borderRadius;
  final bool _completo;

  @override
  Widget build(BuildContext context) {
    final esOscuro = Theme.of(context).brightness == Brightness.dark;
    if (_completo) {
      // Los nombres indican el color del dibujo en las versiones transparentes.
      return Image.asset(
        esOscuro
            ? 'assets/icon/AverIA-light.png'
            : 'assets/icon/AverIA-dark.png',
        width: size,
        semanticLabel: 'AverIA',
      );
    }
    return ClipRRect(
      borderRadius: BorderRadius.circular(borderRadius),
      child: Image.asset(
        esOscuro
            ? 'assets/icon/AverIA-Icon-Dark.png'
            : 'assets/icon/AverIA-Icon-Light.png',
        width: size,
        height: size,
        excludeFromSemantics: true,
      ),
    );
  }
}
