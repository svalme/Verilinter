// Breadth test suite for NO_INOUT_INTERNAL
// Category: connectivity_and_hierarchy
//
// An inout declared in a module body for a name that is not a port of the module: the module declares its ports in
// the header, has no port list, or the name is not in the port list. The language rejects each of these. A body
// declaration of a name that is in the non-ANSI port list is legal: NO_NON_ANSI_INOUT_PORT.

// breadth: reports | An inout declared in the body of a module whose ports are declared in the header is reported.
// pair: inout-in-body-ansi-vs-non-ansi
module ansi_plus_body_inout (
    input wire a,
    inout wire c
);
  inout wire d;
endmodule

// breadth: clean | An inout declared in the body for a name in the non-ANSI port list is not reported here: the language accepts it, and NO_NON_ANSI_INOUT_PORT reports it.
// pair: inout-in-body-ansi-vs-non-ansi
module non_ansi_body_inout (bus);
  inout bus;
  wire bus;
endmodule

// breadth: reports | An inout declared in the body of a module that has no port list is reported.
// pair: inout-in-body-port-list
module no_port_list;
  inout bus;
endmodule

// breadth: clean | The same declaration in a module whose port list names it is not reported here.
// pair: inout-in-body-port-list
module port_list_names_it (bus);
  inout bus;
endmodule

// breadth: reports | An inout declared in the body for a name that is not in the non-ANSI port list is reported.
// pair: inout-in-body-name-in-list
module name_not_in_list (a);
  input a;
  inout bus;
endmodule

// breadth: clean | An inout declared in the body for a name that is in the non-ANSI port list is not reported here.
// pair: inout-in-body-name-in-list
module name_in_list (a, bus);
  input a;
  inout bus;
endmodule

// breadth: reports | A declaration of two names where one is not in the port list is reported once: the language rejects the declaration.
module one_name_is_not_a_port (m);
  inout m, n;
endmodule

// breadth: clean | An ANSI port list inout header declaration is not reported.
module ansi_header_inout (
    inout wire bus
);
endmodule

// breadth: clean | A non-ANSI input declaration in the body is not reported.
module body_input (data_in);
  input [7:0] data_in;
  wire [7:0] data_in;
endmodule

// breadth: clean | An ANSI inout port driven by a tri-state multiplexer is not reported.
module ansi_inout_with_tristate (
    inout  wire [7:0] data_bus,
    input  wire       oe,
    input  wire [7:0] drive_data
);
  assign data_bus = oe ? drive_data : 8'bz;
endmodule

// breadth: clean | An ANSI inout port connected to an internal wire is not reported.
module ansi_inout_connection (
    inout wire [7:0] ext_bus
);
  wire [7:0] internal_net;
  assign internal_net = ext_bus;
endmodule
