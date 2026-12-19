// breadth: reports | A signed argument passed to an unsigned formal.
// pair: signed-to-unsigned
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic signed [3:0] s4;
  logic [3:0] r4;
  initial r4 = fu(s4);
endmodule

// breadth: clean | The same call with an unsigned argument.
// pair: signed-to-unsigned
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic [3:0] r4;
  initial r4 = fu(u4);
endmodule

// breadth: reports | An unsigned argument passed to a signed formal.
// pair: unsigned-to-signed
module top;
  function automatic logic signed [3:0] fs(input logic signed [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic signed [3:0] r4;
  initial r4 = fs(u4);
endmodule

// breadth: clean | The same call with a signed argument.
// pair: unsigned-to-signed
module top;
  function automatic logic signed [3:0] fs(input logic signed [3:0] a);
    return a;
  endfunction
  logic signed [3:0] s4;
  logic signed [3:0] r4;
  initial r4 = fs(s4);
endmodule

// breadth: reports | A task output whose formal is signed, returned to an unsigned variable.
// pair: output
module top;
  task automatic t_out(output logic signed [3:0] o);
    o = -4'sd1;
  endtask
  logic [3:0] u4;
  initial t_out(u4);
endmodule

// breadth: clean | The same call with a signed variable.
// pair: output
module top;
  task automatic t_out(output logic signed [3:0] o);
    o = -4'sd1;
  endtask
  logic signed [3:0] s4;
  initial t_out(s4);
endmodule

// breadth: reports | A signed constant that is negative reads differently in an unsigned formal.
// pair: signed-constant
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = fu(-4'sd5);
endmodule

// breadth: clean | A signed constant that is not negative has the same bits in an unsigned formal.
// pair: signed-constant
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = fu(4'sd5);
endmodule

// breadth: reports | An unsigned argument passed to a signed formal with no cast says nothing of the sign it is meant to have.
// pair: explicit-cast
module top;
  function automatic logic signed [3:0] fs(input logic signed [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic signed [3:0] r4;
  initial r4 = fs(u4);
endmodule

// breadth: clean | An explicit signedness cast states the intent.
// pair: explicit-cast
module top;
  function automatic logic signed [3:0] fs(input logic signed [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic signed [3:0] r4;
  initial r4 = fs($signed(u4));
endmodule

// breadth: reports | A signed argument bound by name to an unsigned formal.
// pair: named-argument
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic signed [3:0] s4;
  logic [3:0] r4;
  initial r4 = fu(.a(s4));
endmodule

// breadth: clean | The same named call with an unsigned argument.
// pair: named-argument
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic [3:0] r4;
  initial r4 = fu(.a(u4));
endmodule

// breadth: reports | A negative unsized literal is signed and reads differently in an unsigned formal.
// pair: unsized-literal
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = fu(-1);
endmodule

// breadth: clean | An unsized decimal literal is signed by the language and reads the same value in an unsigned formal.
// pair: unsized-literal
module top;
  function automatic logic [3:0] fu(input logic [3:0] a);
    return a;
  endfunction
  logic [3:0] r4;
  initial r4 = fu(1);
endmodule

// breadth: clean | A concatenation takes no declared signedness, so an output returned to one has none to compare.
module top;
  task automatic t_out(output logic signed [3:0] o);
    o = -4'sd1;
  endtask
  logic [1:0] hi, lo;
  initial t_out({hi, lo});
endmodule

// breadth: clean | A `ref` argument requires equivalent types, so the compiler rejects a difference of sign there.
module top;
  function automatic logic [3:0] f(ref logic [3:0] a);
    return a;
  endfunction
  logic [3:0] u4;
  logic [3:0] r4;
  initial r4 = f(u4);
endmodule
