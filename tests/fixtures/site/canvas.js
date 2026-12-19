const paint = document.getElementById('paint');
if (paint) {
  const context = paint.getContext('2d');
  if (context) {
    const gradient = context.createLinearGradient(0, 0, 420, 240);
    gradient.addColorStop(0, '#2563eb');
    gradient.addColorStop(1, '#14b8a6');
    context.fillStyle = gradient;
    context.fillRect(0, 0, 420, 240);
    context.fillStyle = '#ffffff';
    context.beginPath();
    context.arc(210, 120, 64, 0, Math.PI * 2);
    context.fill();
  }
}

const glCanvas = document.getElementById('gl');
if (glCanvas) {
  const gl = glCanvas.getContext('webgl') || glCanvas.getContext('experimental-webgl');
  if (gl) {
    gl.clearColor(0.1, 0.2, 0.5, 1.0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    const vertexSource = `
      attribute vec2 position;
      void main() { gl_Position = vec4(position, 0.0, 1.0); }
    `;
    const fragmentSource = `
      precision mediump float;
      uniform vec3 color;
      void main() { gl_FragColor = vec4(color, 1.0); }
    `;
    const compile = (type, source) => {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      return shader;
    };
    const program = gl.createProgram();
    gl.attachShader(program, compile(gl.VERTEX_SHADER, vertexSource));
    gl.attachShader(program, compile(gl.FRAGMENT_SHADER, fragmentSource));
    gl.linkProgram(program);
    gl.useProgram(program);
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-0.8, -0.7, 0.8, -0.7, 0.0, 0.8]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(program, 'position');
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    gl.uniform3f(gl.getUniformLocation(program, 'color'), 0.9, 0.4, 0.2);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
